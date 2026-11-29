package com.processorfreedom.pffireworks.library

import java.math.BigDecimal

/**
 * Reduces any form of a product code to the key used for matching.
 *
 * UPC-A, EAN-13 and GTIN-14 versions of one product differ only by leading zeros,
 * scanners may prepend an AIM symbology prefix, and spreadsheets mangle codes into
 * decimals. The rules mirror the drive builder exactly and are pinned by
 * `spec/barcode-vectors.json`; change both together or scans stop matching.
 */
object Barcode {
    private val aimPrefix = Regex("^\\][A-Za-z][0-9]")
    private val excelDecimal = Regex("^(\\d+)\\.0+$")
    private val excelScientific = Regex("^\\d\\.\\d+[eE]\\+?\\d+$")
    private val notAlnum = Regex("[^A-Za-z0-9]")

    fun matchKey(raw: String?): String {
        if (raw == null) return ""
        var text = raw.trim().replace(aimPrefix, "")
        val decimal = excelDecimal.matchEntire(text)
        if (decimal != null) {
            text = decimal.groupValues[1]
        } else if (excelScientific.matches(text)) {
            runCatching {
                val value = BigDecimal(text)
                if (value.stripTrailingZeros().scale() <= 0) text = value.toBigInteger().toString()
            }
        }
        text = text.replace(notAlnum, "").uppercase()
        if (text.isNotEmpty() && text.all { it.isDigit() }) {
            text = text.trimStart('0').ifEmpty { "0" }
        }
        return text
    }
}
