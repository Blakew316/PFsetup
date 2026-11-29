package com.processorfreedom.pffireworks

import android.app.Application
import android.content.Context
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.processorfreedom.pffireworks.library.LibraryLoader
import com.processorfreedom.pffireworks.library.LinkStore
import com.processorfreedom.pffireworks.library.LoadResult
import com.processorfreedom.pffireworks.scan.Origin
import com.processorfreedom.pffireworks.scan.ScanEvent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import com.processorfreedom.pffireworks.pairing.PairingProtocol
import com.processorfreedom.pffireworks.pairing.PhoneLink
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * The player's brain: loads the drive, reacts to scans, and runs showcase mode.
 *
 * Every scan source (USB scanner keystrokes, later the paired phone) ends up in
 * [onScan], so they all behave identically.
 */
class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val prefs = app.getSharedPreferences("player", Context.MODE_PRIVATE)
    private val _state = MutableStateFlow(UiState(muted = prefs.getBoolean(KEY_MUTED, false)))
    val state: StateFlow<UiState> = _state.asStateFlow()

    private var loadJob: Job? = null
    private var noticeJob: Job? = null
    private var playCounter = 0L
    private val startedAt = System.currentTimeMillis()

    private val links = LinkStore(app)

    /** Catalog and file names first, then barcodes staff linked from the phone. */
    private fun findProduct(code: String) = _state.value.library?.index?.let { index ->
        index.find(code) ?: links.videoFor(code)?.let(index::byVideo)
    }

    private val phone = PhoneLink(
        context = app,
        relayUrl = BuildConfig.RELAY_URL,
        relayKey = BuildConfig.RELAY_KEY,
        scope = viewModelScope,
        onScan = { id, code -> onScan(ScanEvent(code, Origin.Phone), replyTo = id) },
        onScanWithFallback = { id, code, fb ->
            // The drive's own file plays best; otherwise the catalogue demo starts at once (no second message).
            if (findProduct(code) != null) onScan(ScanEvent(code, Origin.Phone), replyTo = id)
            else onStream(id, fb.video, fb.kind, fb.name, fb.brand, fb.category)
        },
        onLink = { id, code, video -> onLink(id, code, video) },
        onPlay = { id, video -> onPlayVideo(id, video) },
        onStream = { id, video, kind, name, brand, category -> onStream(id, video, kind, name, brand, category) },
        onListRequest = { sendProductList() },
        hello = {
            buildJsonObject {
                put("store", _state.value.store.name)
                put("demos", _state.value.productCount)
            }
        },
    )

    init {
        reload()
        viewModelScope.launch { showcaseLoop() }
        if (phone.enabled) {
            phone.start()
            viewModelScope.launch {
                combine(phone.paired, phone.status) { paired, status -> paired to status }.collect { (paired, status) ->
                    _state.update {
                        it.copy(pairing = it.pairing.copy(available = true, paired = paired,
                            online = status == PhoneLink.Status.Online, url = pairingUrl(it.store.name)))
                    }
                }
            }
        }
    }

    /** Staff linked an unknown barcode to a product on the phone: remember it and play it. */
    private fun onLink(replyTo: String, code: String, video: String) {
        val product = _state.value.library?.index?.byVideo(video)
        if (product != null) links.link(code, video)
        onScan(ScanEvent(code, Origin.Phone), replyTo = replyTo)
    }

    /** Sends the drive's products to the phone in pages (realtime messages are size-limited). */
    private fun sendProductList() {
        val products = _state.value.library?.index?.products.orEmpty()
        val pages = products.chunked(200).ifEmpty { listOf(emptyList()) }
        pages.forEachIndexed { i, page ->
            phone.send("products", buildJsonObject {
                put("page", i); put("pages", pages.size)
                put("items", kotlinx.serialization.json.JsonArray(page.map { p ->
                    buildJsonObject { put("v", p.video); put("n", p.name); put("b", p.brand); put("c", p.category) }
                }))
            })
        }
    }

    private fun pairingUrl(store: String) = PairingProtocol.pairingUrl(BuildConfig.PHONE_APP_URL, phone.room, store)

    fun setPairingOpen(open: Boolean) = _state.update {
        it.copy(pairing = it.pairing.copy(open = open, url = pairingUrl(it.store.name)), settingsOpen = false)
    }

    fun forgetPhones() {
        phone.forgetPhones()
        _state.update { it.copy(pairing = it.pairing.copy(paired = false, url = pairingUrl(it.store.name))) }
        notify(Notice.Message("Paired phones disconnected. Scan the new code to pair again.", nextId()))
    }

    fun reload(quiet: Boolean = false) {
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            if (!quiet && _state.value.library == null) _state.update { it.copy(stage = Stage.Loading) }
            val result = withContext(Dispatchers.IO) { runCatching { LibraryLoader.load(getApplication()) }.getOrNull() }
            _state.update { current ->
                when (result) {
                    is LoadResult.Ready -> {
                        val catalog = result.library.index.catalog
                        current.copy(
                            library = result.library,
                            store = catalog.store,
                            showPrice = catalog.settings.showPrice,
                            showcaseAfterSeconds = catalog.settings.showcaseAfterSeconds,
                            muted = if (prefs.contains(KEY_MUTED)) current.muted else catalog.settings.muted,
                            stage = if (current.stage is Stage.Playing) current.stage else Stage.Idle,
                            pairing = if (phone.enabled) current.pairing.copy(url = pairingUrl(catalog.store.name)) else current.pairing,
                        )
                    }
                    is LoadResult.Empty -> current.copy(library = null, stage = Stage.Setup(emptyDriveAt = result.where))
                    LoadResult.NoDrive, null -> current.copy(library = null, stage = Stage.Setup())
                }
            }
        }
    }

    /** A product picked on the phone by reading its box (no barcode): same reply and playback as a scan. */
    private fun onPlayVideo(replyTo: String, video: String) {
        val product = _state.value.library?.index?.byVideo(video)
        respond(product, ScanEvent(video, Origin.Phone), replyTo)
    }

    /**
     * A demo from the shared catalogue, for a product this drive doesn't have. Plays with or without a drive:
     * https video files go to the normal player, YouTube ids to YouTube's embedded player. Anything else
     * (Vimeo / Wistia pages) is refused straight away so the phone can offer the video itself.
     */
    private fun onStream(replyTo: String, video: String, kind: String, name: String, brand: String, category: String) {
        val product = streamProduct(video, kind, name, brand, category)
        phone.send("result", buildJsonObject {
            put("id", replyTo)
            put("code", video)
            put("found", product != null)
            if (product == null) put("reason", "cant-stream")
            else { put("name", product.name); put("brand", product.brand); put("category", product.category) }
        })
        if (product == null) return
        _state.update {
            it.copy(stage = Stage.Playing(product, showcase = false, playId = nextId()), settingsOpen = false,
                notice = null, pairing = it.pairing.copy(open = false), lastScanAtMs = System.currentTimeMillis())
        }
    }

    fun onScan(event: ScanEvent, replyTo: String? = null) = respond(findProduct(event.code), event, replyTo)

    private fun respond(product: com.processorfreedom.pffireworks.library.Product?, event: ScanEvent, replyTo: String?) {
        val current = _state.value
        val library = current.library
        _state.update { it.copy(lastScanAtMs = event.atMs) }
        if (replyTo != null) {
            phone.send("result", buildJsonObject {
                put("id", replyTo)
                put("code", event.code)
                put("found", product != null)
                if (library == null) put("reason", "no-drive")
                product?.let { put("name", it.name); put("brand", it.brand); put("category", it.category) }
            })
        }
        when {
            library == null -> notify(Notice.Message("Plug in the PF Fireworks drive to play demos", nextId()))
            product == null -> notify(Notice.NotFound(event.code.trim(), nextId()))
            else -> _state.update {
                it.copy(stage = Stage.Playing(product, showcase = false, playId = nextId()), settingsOpen = false,
                    notice = null, pairing = it.pairing.copy(open = false))
            }
        }
    }

    fun onPlaybackEnded() {
        val stage = _state.value.stage
        if (stage is Stage.Playing && stage.showcase) playRandomShowcase() else _state.update { it.copy(stage = Stage.Idle) }
    }

    fun onPlaybackFailed(productName: String) {
        notify(Notice.Message("Couldn't play “$productName”. Check this video on the drive.", nextId()))
        _state.update { it.copy(stage = Stage.Idle) }
    }

    fun stopPlayback() {
        _state.update { it.copy(stage = if (it.library != null) Stage.Idle else Stage.Setup(), lastScanAtMs = System.currentTimeMillis()) }
    }

    fun setSettingsOpen(open: Boolean) = _state.update { it.copy(settingsOpen = open) }

    fun toggleMuted() {
        val muted = !_state.value.muted
        prefs.edit().putBoolean(KEY_MUTED, muted).apply()
        _state.update { it.copy(muted = muted) }
    }

    fun notify(notice: Notice) {
        noticeJob?.cancel()
        _state.update { it.copy(notice = notice) }
        noticeJob = viewModelScope.launch {
            delay(if (notice is Notice.NotFound) 3_800 else 5_000)
            _state.update { if (it.notice?.id == notice.id) it.copy(notice = null) else it }
        }
    }

    private suspend fun showcaseLoop() {
        while (viewModelScope.isActive) {
            delay(1_000)
            val s = _state.value
            if (s.stage != Stage.Idle || s.settingsOpen || s.pairing.open || s.showcaseAfterSeconds <= 0 || s.productCount == 0) continue
            val quietSince = maxOf(s.lastScanAtMs, startedAt)
            if (System.currentTimeMillis() - quietSince >= s.showcaseAfterSeconds * 1_000L) playRandomShowcase()
        }
    }

    private fun playRandomShowcase() {
        val products = _state.value.library?.index?.products.orEmpty()
        if (products.isEmpty()) { _state.update { it.copy(stage = Stage.Idle) }; return }
        val previous = (_state.value.stage as? Stage.Playing)?.product
        val pick = products.filter { it != previous }.ifEmpty { products }.random()
        _state.update { it.copy(stage = Stage.Playing(pick, showcase = true, playId = nextId())) }
    }

    private fun nextId() = ++playCounter

    override fun onCleared() { phone.stop() }

    companion object {
        private const val KEY_MUTED = "muted"
        fun scanFromKeyboard(code: String) = ScanEvent(code, Origin.Scanner)
    }
}

private val YOUTUBE_ID = Regex("^[\\w-]{11}$")
private val VIDEO_FILE = Regex("^https://[^\\s]+\\.(mp4|m4v|mov|mkv|webm)(\\?[^\\s]*)?$", RegexOption.IGNORE_CASE)

/** The catalogue video as something this TV can play, or null. */
internal fun streamProduct(video: String, kind: String, name: String, brand: String, category: String): com.processorfreedom.pffireworks.library.Product? {
    val title = name.ifBlank { "Demo" }
    return when {
        kind == "youtube" && YOUTUBE_ID.matches(video) ->
            com.processorfreedom.pffireworks.library.Product(emptyList(), title, "", brand, category, youtube = video)
        kind == "url" && VIDEO_FILE.matches(video) ->
            com.processorfreedom.pffireworks.library.Product(emptyList(), title, "", brand, category, stream = video)
        else -> null
    }
}
