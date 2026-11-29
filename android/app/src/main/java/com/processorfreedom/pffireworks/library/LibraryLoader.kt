package com.processorfreedom.pffireworks.library

import android.content.Context
import android.net.Uri

/** A loaded drive: where it came from and what's on it. */
class Library(val source: LibrarySource, val index: LibraryIndex) {
    fun uriFor(product: Product): Uri = source.videoUri(product.video)
}

sealed interface LoadResult {
    data class Ready(val library: Library) : LoadResult
    /** A PFFireworks folder exists but holds no playable videos. */
    data class Empty(val where: String) : LoadResult
    data object NoDrive : LoadResult
}

object LibraryLoader {
    private const val PREFS = "library"
    private const val KEY_TREE = "tree_uri"

    fun savedTree(context: Context): Uri? =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY_TREE, null)?.let(Uri::parse)

    fun saveTree(context: Context, uri: Uri) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(KEY_TREE, uri.toString()).apply()
    }

    /** Blocking; call from a background thread. */
    fun load(context: Context): LoadResult {
        val sources = buildList {
            savedTree(context)?.let { TreeSource.open(context.contentResolver, it) }?.let(::add)
            addAll(FileSource.discover(context))
            MediaStoreSource.discover(context)?.let(::add)
        }
        var empty: String? = null
        for (source in sources) {
            val files = runCatching { source.videoFiles() }.getOrDefault(emptyList())
            val catalog = source.readText("catalog.json")?.let { runCatching { CatalogParser.parseJson(it) }.getOrNull() }
                ?: source.readText("catalog.csv")?.let { runCatching { CatalogParser.parseCsv(it) }.getOrNull() }
            val index = LibraryIndex.build(catalog, files)
            if (!index.isEmpty) return LoadResult.Ready(Library(source, index))
            empty = empty ?: source.description
        }
        return empty?.let { LoadResult.Empty(it) } ?: LoadResult.NoDrive
    }
}
