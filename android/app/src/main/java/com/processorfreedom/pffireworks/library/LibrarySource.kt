package com.processorfreedom.pffireworks.library

import android.content.ContentResolver
import android.content.Context
import android.net.Uri
import android.os.Build
import android.os.storage.StorageManager
import android.provider.DocumentsContract
import android.provider.MediaStore
import java.io.File

/** Name of the folder the drive builder writes and the app looks for. */
const val LIBRARY_DIR = "PFFireworks"
const val VIDEOS_DIR = "videos"

/**
 * One way of reaching the drive's `PFFireworks` folder.
 *
 * Android TV boxes differ in what they allow: some let the user pick a folder
 * (Storage Access Framework), some allow plain file access, and some only expose
 * videos through the media index. [LibraryLoader] tries them in that order.
 */
interface LibrarySource {
    val description: String
    fun videoFiles(): List<String>
    fun readText(name: String): String?
    fun videoUri(relativePath: String): Uri
}

/** A folder the merchant picked once in Settings (persisted permission). */
class TreeSource(private val resolver: ContentResolver, private val libraryDoc: Uri, private val treeUri: Uri) : LibrarySource {
    override val description = "Chosen folder"
    private val childCache = HashMap<String, List<Pair<String, String>>>()

    private fun children(documentId: String): List<Pair<String, String>> = childCache.getOrPut(documentId) {
        val uri = DocumentsContract.buildChildDocumentsUriUsingTree(treeUri, documentId)
        val out = mutableListOf<Pair<String, String>>()
        resolver.query(uri, arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID,
            DocumentsContract.Document.COLUMN_DISPLAY_NAME), null, null, null)?.use { c ->
            while (c.moveToNext()) out += c.getString(1) to c.getString(0)
        }
        out
    }

    private val rootId get() = DocumentsContract.getDocumentId(libraryDoc)
    private fun videosId(): String? = children(rootId).firstOrNull { it.first.equals(VIDEOS_DIR, true) }?.second

    override fun videoFiles(): List<String> = videosId()?.let { id -> children(id).map { it.first } } ?: emptyList()

    override fun readText(name: String): String? {
        val id = children(rootId).firstOrNull { it.first.equals(name, true) }?.second ?: return null
        val uri = DocumentsContract.buildDocumentUriUsingTree(treeUri, id)
        return runCatching { resolver.openInputStream(uri)?.use { it.readBytes().toString(Charsets.UTF_8) } }.getOrNull()
    }

    override fun videoUri(relativePath: String): Uri {
        val file = relativePath.substringAfterLast('/')
        val id = videosId()?.let { v -> children(v).firstOrNull { it.first == file }?.second }
            ?: error("Video not found: $relativePath")
        return DocumentsContract.buildDocumentUriUsingTree(treeUri, id)
    }

    companion object {
        /** The picked folder may be the drive root or the PFFireworks folder itself. */
        fun open(resolver: ContentResolver, treeUri: Uri): TreeSource? = runCatching {
            val treeDoc = DocumentsContract.buildDocumentUriUsingTree(treeUri, DocumentsContract.getTreeDocumentId(treeUri))
            val probe = TreeSource(resolver, treeDoc, treeUri)
            if (probe.videosId() != null) return probe
            val child = probe.children(DocumentsContract.getTreeDocumentId(treeUri))
                .firstOrNull { it.first.equals(LIBRARY_DIR, true) } ?: return null
            TreeSource(resolver, DocumentsContract.buildDocumentUriUsingTree(treeUri, child.second), treeUri)
                .takeIf { it.videosId() != null }
        }.getOrNull()
    }
}

/** Direct file access (older Android, or boxes that allow reading removable storage). */
class FileSource(private val root: File) : LibrarySource {
    override val description = "USB drive (${root.parentFile?.name ?: root.path})"
    override fun videoFiles(): List<String> = File(root, VIDEOS_DIR).list()?.toList() ?: emptyList()
    override fun readText(name: String): String? =
        root.listFiles()?.firstOrNull { it.name.equals(name, true) }?.let { runCatching { it.readText() }.getOrNull() }
    override fun videoUri(relativePath: String): Uri = Uri.fromFile(File(root, relativePath))

    companion object {
        fun discover(context: Context): List<FileSource> {
            val roots = mutableListOf<File>()
            val storage = context.getSystemService(StorageManager::class.java)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                storage?.storageVolumes?.mapNotNullTo(roots) { it.directory }
            }
            File("/storage").listFiles()?.filterTo(roots) { it.isDirectory && it.name != "self" && it.name != "emulated" }
            File("/mnt/media_rw").listFiles()?.let(roots::addAll)
            return roots.distinct().mapNotNull { volume ->
                val lib = volume.listFiles()?.firstOrNull { it.isDirectory && it.name.equals(LIBRARY_DIR, true) }
                lib?.takeIf { File(it, VIDEOS_DIR).list()?.isNotEmpty() == true }?.let(::FileSource)
            }
        }
    }
}

/**
 * Last resort: the Android media index only shows videos, not catalog files, so
 * products come from file names alone. Still enough to play every demo.
 */
class MediaStoreSource(private val resolver: ContentResolver, private val files: Map<String, Uri>) : LibrarySource {
    override val description = "Media index (file names only)"
    override fun videoFiles(): List<String> = files.keys.toList()
    override fun readText(name: String): String? = null
    override fun videoUri(relativePath: String): Uri = files.getValue(relativePath.substringAfterLast('/'))

    companion object {
        fun discover(context: Context): MediaStoreSource? {
            val resolver = context.contentResolver
            val found = LinkedHashMap<String, Uri>()
            val volumes = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q)
                MediaStore.getExternalVolumeNames(context).map { MediaStore.Video.Media.getContentUri(it) }
            else listOf(MediaStore.Video.Media.EXTERNAL_CONTENT_URI)
            val pathColumn = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q)
                MediaStore.Video.Media.RELATIVE_PATH else @Suppress("DEPRECATION") MediaStore.Video.Media.DATA
            for (collection in volumes) {
                runCatching {
                    resolver.query(collection, arrayOf(MediaStore.Video.Media._ID, MediaStore.Video.Media.DISPLAY_NAME, pathColumn),
                        null, null, null)?.use { c ->
                        while (c.moveToNext()) {
                            val path = c.getString(2) ?: continue
                            if (!path.contains("$LIBRARY_DIR/$VIDEOS_DIR", ignoreCase = true)) continue
                            found[c.getString(1)] = Uri.withAppendedPath(collection, c.getLong(0).toString())
                        }
                    }
                }
            }
            return if (found.isEmpty()) null else MediaStoreSource(resolver, found)
        }
    }
}
