package com.processorfreedom.pffireworks

import android.app.Application
import android.content.Context
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.processorfreedom.pffireworks.library.LibraryLoader
import com.processorfreedom.pffireworks.library.LoadResult
import com.processorfreedom.pffireworks.scan.Origin
import com.processorfreedom.pffireworks.scan.ScanEvent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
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

    init {
        reload()
        viewModelScope.launch { showcaseLoop() }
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
                        )
                    }
                    is LoadResult.Empty -> current.copy(library = null, stage = Stage.Setup(emptyDriveAt = result.where))
                    LoadResult.NoDrive, null -> current.copy(library = null, stage = Stage.Setup())
                }
            }
        }
    }

    fun onScan(event: ScanEvent) {
        val current = _state.value
        val library = current.library
        _state.update { it.copy(lastScanAtMs = event.atMs) }
        if (library == null) {
            notify(Notice.Message("Plug in the PF Fireworks drive to play demos", nextId()))
            return
        }
        val product = library.index.find(event.code)
        if (product == null) {
            notify(Notice.NotFound(event.code.trim(), nextId()))
            return
        }
        _state.update { it.copy(stage = Stage.Playing(product, showcase = false, playId = nextId()), settingsOpen = false, notice = null) }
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
            if (s.stage != Stage.Idle || s.settingsOpen || s.showcaseAfterSeconds <= 0 || s.productCount == 0) continue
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

    companion object {
        private const val KEY_MUTED = "muted"
        fun scanFromKeyboard(code: String) = ScanEvent(code, Origin.Scanner)
    }
}
