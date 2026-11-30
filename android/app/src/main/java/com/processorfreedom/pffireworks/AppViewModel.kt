package com.processorfreedom.pffireworks

import android.app.Application
import android.content.Context
import android.os.Build
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.processorfreedom.pffireworks.account.ActivateResult
import com.processorfreedom.pffireworks.account.CheckResult
import com.processorfreedom.pffireworks.account.DeviceAccount
import com.processorfreedom.pffireworks.account.HttpActivationApi
import com.processorfreedom.pffireworks.account.PrefsDeviceStore
import com.processorfreedom.pffireworks.library.CatalogSync
import com.processorfreedom.pffireworks.library.LibraryLoader
import com.processorfreedom.pffireworks.library.LinkStore
import com.processorfreedom.pffireworks.library.LoadResult
import com.processorfreedom.pffireworks.library.Product
import com.processorfreedom.pffireworks.library.SharedCatalog
import com.processorfreedom.pffireworks.library.StoreInfo
import com.processorfreedom.pffireworks.pairing.PairingProtocol
import com.processorfreedom.pffireworks.pairing.PhoneLink
import com.processorfreedom.pffireworks.scan.Origin
import com.processorfreedom.pffireworks.scan.ScanEvent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.OkHttpClient
import java.util.concurrent.TimeUnit

/**
 * The player's brain: activates the TV, keeps the shared catalogue, loads the (optional) drive,
 * reacts to scans, and runs showcase mode.
 *
 * Every scan source (USB scanner keystrokes, the paired phone) ends up in [onScan], so they all
 * behave identically. Nothing starts (drive, catalogue, phone pairing) until the TV is activated.
 */
class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val prefs = app.getSharedPreferences("player", Context.MODE_PRIVATE)
    private val account = DeviceAccount(HttpActivationApi(BuildConfig.RELAY_URL), PrefsDeviceStore(app))
    private val catalogSync = CatalogSync(
        app.filesDir, BuildConfig.CATALOG_URL,
        OkHttpClient.Builder().connectTimeout(15, TimeUnit.SECONDS).readTimeout(60, TimeUnit.SECONDS).build(),
    )
    private val _state = MutableStateFlow(UiState(muted = prefs.getBoolean(KEY_MUTED, false), stage = Stage.Activation()))
    val state: StateFlow<UiState> = _state.asStateFlow()

    private var loadJob: Job? = null
    private var noticeJob: Job? = null
    /** Everything that runs only while activated; cancelled if the account is switched off. */
    private var services: Job? = null
    private var playCounter = 0L
    private val startedAt = System.currentTimeMillis()

    private val links = LinkStore(app)
    @Volatile private var shared: SharedCatalog? = null

    /** The drive's catalog and file names first, then barcodes staff linked from the phone. */
    private fun findOnDrive(code: String) = _state.value.library?.index?.let { index ->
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
            if (findOnDrive(code) != null) onScan(ScanEvent(code, Origin.Phone), replyTo = id)
            else onStream(id, fb.video, fb.kind, fb.name, fb.brand, fb.category)
        },
        onLink = { id, code, video -> onLink(id, code, video) },
        onPlay = { id, video -> onPlayVideo(id, video) },
        onStream = { id, video, kind, name, brand, category -> onStream(id, video, kind, name, brand, category) },
        onListRequest = { sendProductList() },
        hello = {
            buildJsonObject {
                put("store", _state.value.store.name)
                put("demos", _state.value.productCount + _state.value.catalogCount)
            }
        },
    )

    init {
        if (account.isActivated) startServices(justActivated = false)
    }

    // ---------- activation ----------

    /** A digit from the remote's number keys or the on-screen keypad. The sixth digit sends the code. */
    fun activationDigit(digit: Char) {
        val stage = _state.value.stage as? Stage.Activation ?: return
        if (stage.busy || !digit.isDigit() || stage.code.length >= DeviceAccount.CODE_LENGTH) return
        val code = stage.code + digit
        _state.update { it.copy(stage = stage.copy(code = code, error = null)) }
        if (code.length == DeviceAccount.CODE_LENGTH) activate()
    }

    fun activationDelete() {
        val stage = _state.value.stage as? Stage.Activation ?: return
        if (stage.busy) return
        _state.update { it.copy(stage = stage.copy(code = stage.code.dropLast(1), error = null)) }
    }

    /** Sends the typed code. On success the normal player starts; otherwise the server's message shows. */
    fun activate() {
        val stage = _state.value.stage as? Stage.Activation ?: return
        if (stage.busy) return
        if (stage.code.length < DeviceAccount.CODE_LENGTH) {
            _state.update { it.copy(stage = stage.copy(error = "Enter all ${DeviceAccount.CODE_LENGTH} digits of the code.")) }
            return
        }
        _state.update { it.copy(stage = stage.copy(busy = true, error = null)) }
        viewModelScope.launch {
            when (val result = withContext(Dispatchers.IO) { account.activate(stage.code, Build.MODEL.orEmpty()) }) {
                is ActivateResult.Activated -> startServices(justActivated = true)
                // A fresh start: the next digit begins a new code, with the reason still on screen.
                is ActivateResult.Refused -> _state.update { it.copy(stage = Stage.Activation(error = result.message)) }
            }
        }
    }

    private fun startServices(justActivated: Boolean) {
        if (services?.isActive == true) return
        _state.update {
            it.copy(activated = true, store = StoreInfo(name = account.storeName),
                stage = if (it.stage is Stage.Activation) Stage.Loading else it.stage)
        }
        services = viewModelScope.launch {
            launch { showcaseLoop() }
            launch { catalogLoop() }
            launch { accountLoop(checkFirst = !justActivated) }
            if (phone.enabled) {
                phone.start()
                launch {
                    combine(phone.paired, phone.status) { paired, status -> paired to status }.collect { (paired, status) ->
                        _state.update {
                            it.copy(pairing = it.pairing.copy(available = true, paired = paired,
                                online = status == PhoneLink.Status.Online, url = pairingUrl(it.store.name)))
                        }
                    }
                }
            }
        }
        reload()
    }

    /**
     * The server switched this TV off: stop everything and ask for a new code. Phones paired before are
     * forgotten too (new pairing room), so they can't control the TV once it is activated again,
     * possibly for another store.
     */
    private fun deactivate() {
        services?.cancel(); services = null
        loadJob?.cancel()
        phone.stop()
        phone.forgetPhones()
        _state.value = UiState(
            muted = _state.value.muted,
            stage = Stage.Activation(error = "This TV was signed out of PF Fireworks. Enter a new code from your email."),
        )
    }

    /** Re-checks the device token at start-up and every 6 hours. Only a clear "no" locks the TV. */
    private suspend fun accountLoop(checkFirst: Boolean) {
        if (!checkFirst) delay(RECHECK_MS)
        while (true) {
            val result = withContext(Dispatchers.IO) { account.recheck() }
            when (result) {
                CheckResult.Revoked -> { deactivate(); return }
                is CheckResult.Active -> _state.update { it.copy(store = it.store.copy(name = account.storeName)) }
                CheckResult.Unreachable -> Unit
            }
            delay(if (result == CheckResult.Unreachable) RETRY_MS else RECHECK_MS)
        }
    }

    /** The saved copy at once (offline start), then a fresh download now and every 6 hours. */
    private suspend fun catalogLoop() {
        if (shared == null) withContext(Dispatchers.IO) { catalogSync.cached() }?.let(::useCatalog)
        while (true) {
            val result = withContext(Dispatchers.IO) { catalogSync.download() }
            if (result is CatalogSync.Download.Updated) useCatalog(result.catalog)
            delay(when {
                result != CatalogSync.Download.Failed -> RECHECK_MS
                shared == null -> CATALOG_FIRST_RETRY_MS // e.g. Wi-Fi not up yet after the box booted
                else -> RETRY_MS
            })
        }
    }

    private fun useCatalog(catalog: SharedCatalog) {
        shared = catalog
        val playable = catalog.entries.count { streamProduct(it.video, it.kind, it.name, it.brand, it.category) != null }
        _state.update { it.copy(catalogCount = playable) }
    }

    // ---------- phone ----------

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
        if (!it.activated) it else it.copy(pairing = it.pairing.copy(open = open, url = pairingUrl(it.store.name)), settingsOpen = false)
    }

    fun forgetPhones() {
        phone.forgetPhones()
        _state.update { it.copy(pairing = it.pairing.copy(paired = false, url = pairingUrl(it.store.name))) }
        notify(Notice.Message("Paired phones disconnected. Scan the new code to pair again.", nextId()))
    }

    // ---------- the drive (optional) ----------

    /**
     * Looks for a drive. Without one the player still works (catalogue demos stream); [report] says
     * what was found, for when staff asked from Settings.
     */
    fun reload(report: Boolean = false) {
        if (!_state.value.activated) return
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            val result = withContext(Dispatchers.IO) { runCatching { LibraryLoader.load(getApplication()) }.getOrNull() }
            _state.update { current ->
                val stage = if (current.stage == Stage.Loading) Stage.Idle else current.stage
                when (result) {
                    is LoadResult.Ready -> {
                        val catalog = result.library.index.catalog
                        current.copy(
                            library = result.library,
                            showPrice = catalog.settings.showPrice,
                            showcaseAfterSeconds = catalog.settings.showcaseAfterSeconds,
                            muted = if (prefs.contains(KEY_MUTED)) current.muted else catalog.settings.muted,
                            stage = stage,
                        )
                    }
                    else -> current.copy(library = null, stage = stage)
                }
            }
            if (report) notify(Notice.Message(when (result) {
                is LoadResult.Ready -> "Drive found: ${"%,d".format(result.library.index.products.size)} demos. They play first."
                is LoadResult.Empty -> "Found the PFFireworks folder (${result.where}), but no videos in it."
                else -> "No drive found. Demos stream from the PF catalogue."
            }, nextId()))
        }
    }

    // ---------- scans and playback ----------

    /** A product picked on the phone by reading its box (no barcode): same reply and playback as a scan. */
    private fun onPlayVideo(replyTo: String, video: String) {
        val product = _state.value.library?.index?.byVideo(video)
        respond(product, ScanEvent(video, Origin.Phone), replyTo)
    }

    /**
     * A demo from the shared catalogue that the phone found, for a product this drive doesn't have. Plays
     * with or without a drive: https video files go to the normal player, YouTube ids to YouTube's embedded
     * player, Vimeo / Wistia links to their own players. Anything else is refused straight away so the
     * phone can offer the video itself.
     */
    private fun onStream(replyTo: String, video: String, kind: String, name: String, brand: String, category: String) {
        if (!_state.value.activated) return
        val product = streamProduct(video, kind, name, brand, category)
        phone.send("result", PairingProtocol.result(replyTo, video, product, reason = "cant-stream"))
        if (product != null) play(product)
    }

    /**
     * A scanned code: the drive's own file first, then the shared catalogue's demo. When the catalogue
     * has a video this TV can't play, the phone is told ("cant-stream") so it can offer it itself.
     */
    fun onScan(event: ScanEvent, replyTo: String? = null) {
        if (!_state.value.activated) return
        findOnDrive(event.code)?.let { return respond(it, event, replyTo) }
        val entry = shared?.find(event.code)
        val streamed = entry?.let { streamProduct(it.video, it.kind, it.name, it.brand, it.category) }
        respond(streamed, event, replyTo, reason = if (entry != null && entry.video.isNotEmpty()) "cant-stream" else null)
    }

    private fun respond(product: Product?, event: ScanEvent, replyTo: String?, reason: String? = null) {
        _state.update { it.copy(lastScanAtMs = event.atMs) }
        if (replyTo != null) phone.send("result", PairingProtocol.result(replyTo, event.code, product, reason))
        when {
            product != null -> play(product)
            reason == "cant-stream" && event.origin == Origin.Phone -> Unit // the phone offers the video itself
            else -> notify(Notice.NotFound(event.code.trim(), nextId()))
        }
    }

    private fun play(product: Product) = _state.update {
        it.copy(stage = Stage.Playing(product, showcase = false, playId = nextId()), settingsOpen = false,
            notice = null, pairing = it.pairing.copy(open = false), lastScanAtMs = System.currentTimeMillis())
    }

    fun onPlaybackEnded() {
        val stage = _state.value.stage
        if (stage is Stage.Playing && stage.showcase) playRandomShowcase()
        else if (stage is Stage.Playing) _state.update { it.copy(stage = Stage.Idle) }
    }

    fun onPlaybackFailed(productName: String) {
        val fromDrive = (_state.value.stage as? Stage.Playing)?.product?.video?.isNotEmpty() == true
        val hint = if (fromDrive) "Check this video on the drive." else "Check the TV's internet connection."
        notify(Notice.Message("Couldn't play “$productName”. $hint", nextId()))
        _state.update { if (it.stage is Stage.Playing) it.copy(stage = Stage.Idle) else it }
    }

    fun stopPlayback() {
        _state.update { if (it.stage is Stage.Playing) it.copy(stage = Stage.Idle, lastScanAtMs = System.currentTimeMillis()) else it }
    }

    fun setSettingsOpen(open: Boolean) = _state.update { if (it.activated) it.copy(settingsOpen = open) else it }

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
        private const val RECHECK_MS = 6 * 60 * 60_000L
        private const val RETRY_MS = 60 * 60_000L
        private const val CATALOG_FIRST_RETRY_MS = 2 * 60_000L
        fun scanFromKeyboard(code: String) = ScanEvent(code, Origin.Scanner)
    }
}

private val YOUTUBE_ID = Regex("^[\\w-]{11}$")
private val VIDEO_FILE = Regex("^https://[^\\s]+\\.(mp4|m4v|mov|mkv|webm)(\\?[^\\s]*)?$", RegexOption.IGNORE_CASE)
/** vimeo.com/123, vimeo.com/123/abcdef (unlisted), player.vimeo.com/video/123?h=abcdef */
private val VIMEO = Regex("^https?://(?:www\\.)?vimeo\\.com/(\\d{1,12})(?:/([0-9a-f]{6,20}))?/?(?:[?#].*)?$", RegexOption.IGNORE_CASE)
private val VIMEO_PLAYER = Regex("^https?://player\\.vimeo\\.com/video/(\\d{1,12})/?(?:\\?(?:.*&)?h=([0-9a-f]{6,20}))?.*$", RegexOption.IGNORE_CASE)
/** jakes.wistia.com/medias/abc1234567, fast.wistia.net/embed/iframe/abc1234567 */
private val WISTIA = Regex("^https?://(?:[\\w-]+\\.)?wistia\\.(?:com|net)/(?:medias|embed/iframe)/([a-z0-9]{10})/?(?:[?#].*)?$", RegexOption.IGNORE_CASE)

/** The catalogue video as something this TV can play, or null. */
internal fun streamProduct(video: String, kind: String, name: String, brand: String, category: String): Product? {
    val title = name.ifBlank { "Demo" }
    fun product(stream: String = "", youtube: String = "", embed: String = "") =
        Product(emptyList(), title, "", brand, category, stream = stream, youtube = youtube, embed = embed)
    if (kind == "youtube") return if (YOUTUBE_ID.matches(video)) product(youtube = video) else null
    if (kind != "url") return null
    if (VIDEO_FILE.matches(video)) return product(stream = video)
    (VIMEO.matchEntire(video) ?: VIMEO_PLAYER.matchEntire(video))?.let { m ->
        val hash = m.groupValues[2].lowercase()
        return product(embed = "https://player.vimeo.com/video/${m.groupValues[1]}?autoplay=1" + if (hash.isNotEmpty()) "&h=$hash" else "")
    }
    WISTIA.matchEntire(video)?.let { m ->
        return product(embed = "https://fast.wistia.net/embed/iframe/${m.groupValues[1].lowercase()}?autoPlay=true")
    }
    return null
}
