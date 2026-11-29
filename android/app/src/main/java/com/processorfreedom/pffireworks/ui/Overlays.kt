package com.processorfreedom.pffireworks.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.foundation.Canvas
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
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.processorfreedom.pffireworks.Notice
import com.processorfreedom.pffireworks.ui.theme.PF
import com.processorfreedom.pffireworks.ui.theme.Type

/** Short-lived message at the top of the screen (unknown code, drive problems). */
@Composable
fun NoticeOverlay(notice: Notice?) {
    Box(Modifier.fillMaxSize().padding(top = 40.dp, end = 48.dp), contentAlignment = Alignment.TopEnd) {
        AnimatedVisibility(
            visible = notice != null,
            enter = fadeIn() + slideInHorizontally { it / 3 },
            exit = fadeOut() + slideOutHorizontally { it / 3 },
        ) {
            val last = notice ?: return@AnimatedVisibility
            Glass(strong = true) {
                Row(Modifier.widthIn(max = 520.dp).padding(horizontal = 22.dp, vertical = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                    Canvas(Modifier.size(8.dp)) { drawCircle(if (last is Notice.NotFound) PF.Accent else PF.Secondary) }
                    Spacer(Modifier.width(16.dp))
                    Column {
                        when (last) {
                            is Notice.NotFound -> {
                                Text("No demo for this one yet", style = Type.Heading)
                                Spacer(Modifier.height(4.dp))
                                Text("Ask our team about something similar", style = Type.Meta)
                                Spacer(Modifier.height(2.dp))
                                Text(last.code, style = Type.Eyebrow)
                            }
                            is Notice.Message -> Text(last.text, style = Type.Meta.copy(color = PF.Ink))
                        }
                    }
                }
            }
        }
    }
}
