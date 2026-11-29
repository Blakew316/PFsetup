package com.processorfreedom.pffireworks.ui

import android.graphics.Bitmap
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.qrcode.QRCodeWriter
import com.google.zxing.qrcode.decoder.ErrorCorrectionLevel
import com.processorfreedom.pffireworks.Pairing
import com.processorfreedom.pffireworks.ui.theme.PF
import com.processorfreedom.pffireworks.ui.theme.Type

/** Crisp QR code. Dark modules on warm white: inverted codes don't scan on every phone. */
@Composable
fun QrCode(content: String, size: Dp, modifier: Modifier = Modifier) {
    val bitmap = remember(content) {
        val matrix = QRCodeWriter().encode(content, BarcodeFormat.QR_CODE, 0, 0,
            mapOf(EncodeHintType.MARGIN to 2, EncodeHintType.ERROR_CORRECTION to ErrorCorrectionLevel.M))
        val ink = PF.Night.toArgb(); val paper = PF.Ink.toArgb()
        Bitmap.createBitmap(matrix.width, matrix.height, Bitmap.Config.ARGB_8888).apply {
            for (x in 0 until matrix.width) for (y in 0 until matrix.height) setPixel(x, y, if (matrix[x, y]) ink else paper)
        }.asImageBitmap()
    }
    Image(bitmap, contentDescription = "Pairing code", filterQuality = FilterQuality.None,
        modifier = modifier.size(size).clip(RoundedCornerShape(10.dp)))
}

/** Shown in the idle screen's corner until a merchant's phone has paired once. */
@Composable
fun PairingCard(pairing: Pairing, modifier: Modifier = Modifier) {
    Glass(modifier) {
        Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            QrCode(pairing.url, 84.dp)
            Spacer(Modifier.width(16.dp))
            Column(Modifier.widthIn(max = 210.dp)) {
                Text("STAFF", style = Type.Eyebrow.copy(color = PF.Accent))
                Spacer(Modifier.height(4.dp))
                Text("Scan with your phone to use it as a wireless scanner", style = Type.Meta.copy(color = PF.Ink))
            }
        }
    }
}

/** Full pairing screen, opened from Settings → Pair a phone. */
@Composable
fun PairingScreen(pairing: Pairing, onForget: () -> Unit, onClose: () -> Unit) {
    val focus = remember { FocusRequester() }
    AnimatedVisibility(pairing.open, enter = fadeIn(), exit = fadeOut()) {
        Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = 0.72f)), contentAlignment = Alignment.Center) {
            AnimatedVisibility(pairing.open, enter = scaleIn(initialScale = 0.96f) + fadeIn()) {
                Glass(strong = true) {
                    Row(Modifier.padding(36.dp), verticalAlignment = Alignment.CenterVertically) {
                        QrCode(pairing.url, 220.dp)
                        Spacer(Modifier.width(40.dp))
                        Column(Modifier.widthIn(max = 380.dp)) {
                            Text("PAIR A PHONE", style = Type.Eyebrow.copy(color = PF.Accent))
                            Spacer(Modifier.height(12.dp))
                            Text("Your phone becomes a wireless scanner.", style = Type.Title.copy(fontSize = Type.Title.fontSize * 0.8f, lineHeight = Type.Title.lineHeight * 0.8f))
                            Spacer(Modifier.height(18.dp))
                            PairStep("1", "Open the phone's camera and point it at the code.")
                            PairStep("2", "Tap the link. Add it to your home screen when asked.")
                            PairStep("3", "Scan any product's barcode with the phone. It plays here.")
                            Spacer(Modifier.height(10.dp))
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                StatusDot(if (pairing.online) PF.Accent else PF.InkFaint)
                                Spacer(Modifier.width(10.dp))
                                Text(
                                    when {
                                        !pairing.online -> "Connecting to the pairing service…"
                                        pairing.paired -> "A phone is paired with this TV"
                                        else -> "Ready to pair"
                                    },
                                    style = Type.Meta,
                                )
                            }
                            Spacer(Modifier.height(24.dp))
                            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                PFButton("Done", onClose, Modifier.focusRequester(focus))
                                PFButton("Disconnect all phones", onForget)
                            }
                        }
                    }
                }
            }
        }
        if (!LocalInspectionMode.current) LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
    }
}

@Composable
private fun PairStep(n: String, text: String) {
    Row(Modifier.padding(bottom = 10.dp)) {
        Text(n, style = Type.Meta.copy(color = PF.Accent))
        Spacer(Modifier.width(12.dp))
        Text(text, style = Type.Meta)
    }
}

@Composable
private fun StatusDot(color: Color) {
    Canvas(Modifier.size(7.dp)) { drawCircle(color) }
}
