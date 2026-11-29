package com.processorfreedom.pffireworks

import com.processorfreedom.pffireworks.library.Library
import com.processorfreedom.pffireworks.library.Product
import com.processorfreedom.pffireworks.library.StoreInfo

sealed interface Stage {
    data object Loading : Stage
    /** No drive found, or a drive with nothing playable on it. */
    data class Setup(val emptyDriveAt: String? = null) : Stage
    data object Idle : Stage
    /** [showcase] = picked automatically while nobody was scanning (plays muted). */
    data class Playing(val product: Product, val showcase: Boolean, val playId: Long) : Stage
}

sealed interface Notice {
    val id: Long
    data class NotFound(val code: String, override val id: Long) : Notice
    data class Message(val text: String, override val id: Long) : Notice
}

data class UiState(
    val stage: Stage = Stage.Loading,
    val library: Library? = null,
    val store: StoreInfo = StoreInfo(),
    val muted: Boolean = false,
    val showPrice: Boolean = true,
    val showcaseAfterSeconds: Int = 90,
    val notice: Notice? = null,
    val settingsOpen: Boolean = false,
    val lastScanAtMs: Long = 0L,
    /** Phone pairing: QR target, whether any phone has paired, and whether the pairing screen is open. */
    val pairing: Pairing = Pairing(),
    /** Only for previews and screenshot tests, where there is no real drive. */
    val previewCount: Int = 0,
) {
    val productCount: Int get() = library?.index?.products?.size ?: previewCount
}

data class Pairing(
    val available: Boolean = false,
    val url: String = "",
    val paired: Boolean = false,
    val online: Boolean = false,
    val open: Boolean = false,
)
