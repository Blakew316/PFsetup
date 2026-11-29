package com.processorfreedom.pffireworks.scan

/**
 * Turns keystrokes from a USB/Bluetooth barcode scanner into whole codes.
 *
 * Scanners "type" a code in a burst (a few ms per character) and usually finish
 * with Enter. People pressing number keys on a TV remote type slowly, so a long
 * pause between characters starts over instead of producing a false scan. If the
 * scanner is set up without Enter, a pause after a long enough burst completes
 * the code.
 */
class ScanBuffer(
    private val maxGapMs: Long = 250,
    private val idleCompleteMs: Long = 300,
    private val minLength: Int = 3,
    private val minLengthWithoutEnter: Int = 6,
) {
    private val buffer = StringBuilder()
    private var lastAt = 0L

    val isEmpty: Boolean get() = buffer.isEmpty()

    /** Feed one printable character. */
    fun onChar(c: Char, nowMs: Long) {
        if (buffer.isNotEmpty() && nowMs - lastAt > maxGapMs) buffer.clear()
        if (buffer.length < 64) buffer.append(c)
        lastAt = nowMs
    }

    /** Enter was pressed. Returns the finished code, or null if there was nothing scanner-like. */
    fun onEnter(nowMs: Long): String? {
        val stale = buffer.isNotEmpty() && nowMs - lastAt > maxGapMs
        val code = buffer.toString().trim()
        buffer.clear()
        return if (!stale && code.length >= minLength) code else null
    }

    /** Call periodically; completes codes from scanners configured without Enter. */
    fun onTick(nowMs: Long): String? {
        if (buffer.isEmpty() || nowMs - lastAt < idleCompleteMs) return null
        val code = buffer.toString().trim()
        buffer.clear()
        return if (code.length >= minLengthWithoutEnter) code else null
    }
}
