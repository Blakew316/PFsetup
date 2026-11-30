package com.processorfreedom.pffireworks

import androidx.compose.ui.test.junit4.createComposeRule
import com.github.takahirom.roborazzi.captureRoboImage
import com.processorfreedom.pffireworks.library.Product
import com.processorfreedom.pffireworks.library.StoreInfo
import com.processorfreedom.pffireworks.ui.PFActions
import com.processorfreedom.pffireworks.ui.PFRoot
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Renders every screen at TV size (1920x1080) so design changes can be reviewed as images.
 * Run: ./gradlew :app:recordRoborazziDebug  → app/build/outputs/roborazzi/
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w960dp-h540dp-land-xhdpi")
class ScreenshotTest {
    @get:Rule val compose = createComposeRule()

    private val store = StoreInfo("Elite Fireworks Supercenter", "Every product. Every demo. On demand.")
    private val product = Product(
        codes = listOf("BP2453"), name = "Light Brigade", video = "videos/BP2453__Light Brigade.mp4",
        brand = "Brothers Pyrotechnics", category = "500 Gram Multishot", shots = 42, price = "$98.88",
        effects = listOf("gold crackle", "red peony", "silver strobe"),
    )

    private fun shoot(name: String, state: UiState) {
        compose.mainClock.autoAdvance = false
        compose.setContent { PFRoot(state, PFActions(), animate = false) }
        compose.mainClock.advanceTimeBy(1_200)
        compose.onRoot().captureRoboImage("build/outputs/roborazzi/$name.png")
    }

    private fun androidx.compose.ui.test.junit4.ComposeContentTestRule.onRoot() =
        onNode(androidx.compose.ui.test.isRoot())

    @Test fun idle() = shoot("1-idle", UiState(stage = Stage.Idle, store = store, lastScanAtMs = 1).withCount(168))

    @Test fun idleNoDrive() = shoot("1b-idle-no-drive", UiState(stage = Stage.Idle, store = store, catalogCount = 14_850, pairing = pairing))

    @Test fun notFound() = shoot("2-not-found",
        UiState(stage = Stage.Idle, store = store, notice = Notice.NotFound("071234567890", 1)).withCount(168))

    @Test fun playing() = shoot("3-playing",
        UiState(stage = Stage.Playing(product, showcase = false, playId = 1), store = store))

    @Test fun showcase() = shoot("4-showcase",
        UiState(stage = Stage.Playing(product.copy(price = ""), showcase = true, playId = 2), store = store, muted = true))

    @Test fun activation() = shoot("5-activation", UiState(stage = Stage.Activation(code = "4821")))

    @Test fun activationError() = shoot("5b-activation-error",
        UiState(stage = Stage.Activation(error = "That code isn't valid. Check the email, or ask for a new code.")))

    @Test fun activating() = shoot("5c-activating", UiState(stage = Stage.Activation(code = "482193", busy = true)))

    @Test fun loading() = shoot("0-loading", UiState(stage = Stage.Loading))


    private val pairing = Pairing(available = true, url = "https://blakew316.github.io/PFsetup/#pair=0123456789abcdef0123456789abcdef&store=Elite", online = true)

    @Test fun idleUnpaired() = shoot("7-idle-unpaired", UiState(stage = Stage.Idle, store = store, pairing = pairing).withCount(168))

    @Test fun pairing() = shoot("8-pairing", UiState(stage = Stage.Idle, store = store, pairing = pairing.copy(open = true)).withCount(168))

    @Test fun settings() = shoot("6-settings",
        UiState(stage = Stage.Idle, store = store, settingsOpen = true, catalogCount = 14_850, pairing = pairing.copy(paired = true)).withCount(168))
}

/** Test helper: the idle screen only needs a count, not a real drive. */
private fun UiState.withCount(n: Int) = copy(previewCount = n)
