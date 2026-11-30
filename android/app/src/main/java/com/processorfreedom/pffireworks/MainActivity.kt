package com.processorfreedom.pffireworks

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.KeyEvent
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.lifecycleScope
import com.processorfreedom.pffireworks.library.LibraryLoader
import com.processorfreedom.pffireworks.scan.ScanBuffer
import com.processorfreedom.pffireworks.ui.PFActions
import com.processorfreedom.pffireworks.ui.PFRoot
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch

/**
 * The only screen. Owns the hardware side: scanner keystrokes, the remote, USB
 * drive events, and Android permissions. Everything else lives in [AppViewModel].
 */
class MainActivity : ComponentActivity() {
    private val vm: AppViewModel by viewModels()
    private val scanBuffer = ScanBuffer()
    private var autoStartEnabled by mutableStateOf(false)

    private val pickFolder = registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri: Uri? ->
        if (uri != null) {
            runCatching { contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) }
            LibraryLoader.saveTree(this, uri)
            vm.setSettingsOpen(false)
            vm.reload(report = true)
        }
    }

    private val askPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { vm.reload() }

    /** Reload as soon as a USB drive is plugged in or removed. */
    private val mediaReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            lifecycleScope.launch {
                delay(1_500) // give the box a moment to mount and index the drive
                vm.reload()
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        // The drive is optional and only read once the TV is activated, so ask for access then.
        lifecycleScope.launch { vm.state.first { it.activated }; requestVideoPermission() }

        setContent {
            val state by vm.state.collectAsStateWithLifecycle()
            PFRoot(
                state = state,
                autoStartEnabled = autoStartEnabled,
                actions = PFActions(
                    reload = { vm.reload(report = true) },
                    chooseFolder = ::chooseFolder,
                    toggleSound = vm::toggleMuted,
                    autoStart = ::openAutoStartSettings,
                    closeSettings = { vm.setSettingsOpen(false) },
                    playbackEnded = vm::onPlaybackEnded,
                    playbackFailed = vm::onPlaybackFailed,
                    pairPhone = { vm.setPairingOpen(true) },
                    closePairing = { vm.setPairingOpen(false) },
                    forgetPhones = vm::forgetPhones,
                    activationDigit = vm::activationDigit,
                    activationDelete = vm::activationDelete,
                    activate = vm::activate,
                ),
            )
        }

        // Scanners configured without Enter: complete the code after a short pause.
        lifecycleScope.launch {
            while (true) {
                delay(100)
                scanBuffer.onTick(System.currentTimeMillis())?.let { vm.onScan(AppViewModel.scanFromKeyboard(it)) }
            }
        }
    }

    override fun onStart() {
        super.onStart()
        val filter = IntentFilter().apply {
            addAction(Intent.ACTION_MEDIA_MOUNTED)
            addAction(Intent.ACTION_MEDIA_UNMOUNTED)
            addAction(Intent.ACTION_MEDIA_EJECT)
            addAction(Intent.ACTION_MEDIA_REMOVED)
            addAction(Intent.ACTION_MEDIA_SCANNER_FINISHED)
            addDataScheme("file")
        }
        ContextCompat.registerReceiver(this, mediaReceiver, filter, ContextCompat.RECEIVER_EXPORTED)
        autoStartEnabled = BootReceiver.canAutoStart(this)
    }

    override fun onStop() {
        unregisterReceiver(mediaReceiver)
        super.onStop()
    }

    override fun onResume() {
        super.onResume()
        if (vm.state.value.library == null) vm.reload()
    }

    /**
     * Scanner keystrokes are captured here before any UI sees them, so a scan works
     * on every screen. Remote navigation (D-pad, OK, Back) passes through.
     */
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        val now = System.currentTimeMillis()
        val code = event.keyCode
        if (vm.state.value.stage is Stage.Activation) activationKey(event)?.let { return it }
        val isEnter = code == KeyEvent.KEYCODE_ENTER || code == KeyEvent.KEYCODE_NUMPAD_ENTER
        val char = event.getUnicodeChar(event.metaState)
        val printable = char != 0 && !Character.isISOControl(char) && !isNavigationKey(code)

        if (printable) {
            if (event.action == KeyEvent.ACTION_DOWN) scanBuffer.onChar(char.toChar(), now)
            return true
        }
        if (isEnter && !scanBuffer.isEmpty) {
            if (event.action == KeyEvent.ACTION_DOWN) scanBuffer.onEnter(now)?.let { vm.onScan(AppViewModel.scanFromKeyboard(it)) }
            return true
        }
        if (event.action == KeyEvent.ACTION_UP) {
            val state = vm.state.value
            when {
                code == KeyEvent.KEYCODE_BACK && state.pairing.open -> { vm.setPairingOpen(false); return true }
                code == KeyEvent.KEYCODE_BACK && state.settingsOpen -> { vm.setSettingsOpen(false); return true }
                code == KeyEvent.KEYCODE_BACK && state.stage is Stage.Playing -> { vm.stopPlayback(); return true }
                code == KeyEvent.KEYCODE_BACK && state.stage == Stage.Idle -> return true // stay on screen (kiosk)
                (code == KeyEvent.KEYCODE_MENU || code == KeyEvent.KEYCODE_DPAD_CENTER || code == KeyEvent.KEYCODE_SETTINGS) &&
                    !state.settingsOpen && !state.pairing.open && state.stage == Stage.Idle -> { vm.setSettingsOpen(true); return true }
            }
        }
        if (event.action == KeyEvent.ACTION_DOWN && code == KeyEvent.KEYCODE_BACK) {
            val state = vm.state.value
            if (state.settingsOpen || state.pairing.open || state.stage is Stage.Playing || state.stage == Stage.Idle) return true
        }
        return super.dispatchKeyEvent(event)
    }

    /**
     * On the activation screen the remote's number keys type the code and Delete / Back remove a digit.
     * Other typed characters (a scanner) are ignored; arrows and OK move around the on-screen keypad.
     */
    private fun activationKey(event: KeyEvent): Boolean? {
        val code = event.keyCode
        val down = event.action == KeyEvent.ACTION_DOWN
        val digit = when (code) {
            in KeyEvent.KEYCODE_0..KeyEvent.KEYCODE_9 -> '0' + (code - KeyEvent.KEYCODE_0)
            in KeyEvent.KEYCODE_NUMPAD_0..KeyEvent.KEYCODE_NUMPAD_9 -> '0' + (code - KeyEvent.KEYCODE_NUMPAD_0)
            else -> null
        }
        val stage = vm.state.value.stage as? Stage.Activation
        return when {
            digit != null -> { if (down) vm.activationDigit(digit); true }
            code == KeyEvent.KEYCODE_DEL || code == KeyEvent.KEYCODE_FORWARD_DEL -> { if (down) vm.activationDelete(); true }
            code == KeyEvent.KEYCODE_BACK && stage != null && stage.code.isNotEmpty() -> { if (down) vm.activationDelete(); true }
            isNavigationKey(code) || code == KeyEvent.KEYCODE_ENTER || code == KeyEvent.KEYCODE_NUMPAD_ENTER -> null
            event.getUnicodeChar(event.metaState).let { it != 0 && !Character.isISOControl(it) } -> true
            else -> null
        }
    }

    private fun isNavigationKey(code: Int) = code in setOf(
        KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_DPAD_RIGHT,
        KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_BACK, KeyEvent.KEYCODE_TAB, KeyEvent.KEYCODE_SPACE,
    )

    private fun chooseFolder() {
        try {
            pickFolder.launch(null)
        } catch (_: ActivityNotFoundException) {
            vm.notify(Notice.Message("This TV box has no folder picker. The drive is found automatically when plugged in.", System.nanoTime()))
        }
    }

    private fun requestVideoPermission() {
        val permission = if (Build.VERSION.SDK_INT >= 33) Manifest.permission.READ_MEDIA_VIDEO else Manifest.permission.READ_EXTERNAL_STORAGE
        if (ContextCompat.checkSelfPermission(this, permission) != PackageManager.PERMISSION_GRANTED) askPermission.launch(permission)
    }

    /** Auto-start needs "Display over other apps"; Google TV hides that page on some boxes (see docs/TV_SETUP.md). */
    private fun openAutoStartSettings() {
        if (BootReceiver.canAutoStart(this)) {
            vm.notify(Notice.Message("Already on. To turn it off, remove “Display over other apps” for PF Fireworks.", System.nanoTime()))
            return
        }
        val intent = Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName"))
        try {
            startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            vm.notify(Notice.Message("This box hides that setting. Your installer can enable it (see the TV setup guide).", System.nanoTime()))
        }
    }
}
