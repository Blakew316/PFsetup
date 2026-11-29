package com.processorfreedom.pffireworks.library

/**
 * Everything the TV can play, indexed by barcode key.
 *
 * Catalog entries come first; videos on the drive that the catalog doesn't mention
 * are added from their file names, so plain yt-dlp downloads work alongside a built
 * catalog. If two entries claim the same code, the catalog wins.
 */
class LibraryIndex private constructor(
    val catalog: Catalog,
    val products: List<Product>,
    private val byKey: Map<String, Product>,
    val warnings: List<String>,
) {
    fun find(scanned: String): Product? = Barcode.matchKey(scanned).takeIf { it.isNotEmpty() }?.let(byKey::get)

    /** The product whose video is at [video] (used for barcodes staff linked on the shelf). */
    fun byVideo(video: String): Product? = products.firstOrNull { it.video == video }

    val isEmpty: Boolean get() = products.isEmpty()

    companion object {
        val EMPTY = LibraryIndex(Catalog(), emptyList(), emptyMap(), emptyList())

        /**
         * @param catalog parsed catalog, or null when the drive has none.
         * @param videoFiles file names found in the `videos/` folder.
         */
        fun build(catalog: Catalog?, videoFiles: Collection<String>): LibraryIndex {
            val warnings = mutableListOf<String>()
            val present = videoFiles.toSet()
            val byKey = LinkedHashMap<String, Product>()
            val products = mutableListOf<Product>()

            fun add(product: Product, source: String) {
                val fresh = product.keys.filter { it !in byKey }
                product.keys.filter { it in byKey }.forEach {
                    warnings += "Code $it on \"${product.name}\" is already used by \"${byKey.getValue(it).name}\" ($source ignored)"
                }
                if (fresh.isEmpty()) return
                products += product
                fresh.forEach { byKey[it] = product }
            }

            val listed = mutableSetOf<String>()
            catalog?.products?.forEach { product ->
                val file = product.video.substringAfterLast('/')
                listed += file
                if (file in present) add(product, "catalog") else warnings += "Missing video for \"${product.name}\": ${product.video}"
            }
            present.filter { it !in listed }.sorted().forEach { file ->
                val parsed = FileNames.parse(file) ?: return@forEach
                add(Product(codes = parsed.codes, name = parsed.name, video = "videos/$file"), "file name")
            }
            return LibraryIndex(catalog ?: Catalog(), products.sortedBy { it.name.lowercase() }, byKey, warnings)
        }
    }
}
