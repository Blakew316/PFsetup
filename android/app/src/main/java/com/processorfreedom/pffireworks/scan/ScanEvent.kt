package com.processorfreedom.pffireworks.scan

/** Where a scan came from. The phone scanner (paired over the internet) arrives as [Origin.Phone]. */
enum class Origin { Scanner, Phone }

data class ScanEvent(val code: String, val origin: Origin, val atMs: Long = System.currentTimeMillis())
