package com.processorfreedom.pffireworks.library

/**
 * Video file names that carry their own codes: `071234567890+BP2453__Light Brigade.mp4`.
 *
 * Lets merchants fill a drive with nothing but plain yt-dlp commands. Same rules as
 * the drive builder's `naming.py`.
 */
object FileNames {
    private const val SEPARATOR = "__"
    private val code = Regex("[A-Za-z0-9]+")
    private val bareNumber = Regex("\\d{6,14}")
    val videoExtensions = setOf("mp4", "m4v", "mkv", "webm", "mov")

    data class Parsed(val codes: List<String>, val name: String)

    fun parse(fileName: String): Parsed? {
        val dot = fileName.lastIndexOf('.')
        if (dot <= 0) return null
        if (fileName.substring(dot + 1).lowercase() !in videoExtensions) return null
        if (fileName.startsWith(".") || fileName.contains(".part")) return null
        val stem = fileName.substring(0, dot)
        val (codePart, name) = when {
            stem.contains(SEPARATOR) -> stem.substringBefore(SEPARATOR) to stem.substringAfter(SEPARATOR).trim()
            bareNumber.matches(stem) -> stem to ""
            else -> return null
        }
        val codes = codePart.split('+').filter { code.matches(it) }
        if (codes.isEmpty()) return null
        return Parsed(codes, name.ifEmpty { codes.first() })
    }
}
