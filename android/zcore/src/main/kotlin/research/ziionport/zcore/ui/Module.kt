package research.ziionport.zcore.ui

import android.net.Uri
import android.view.View

/** Services a hosting Activity offers to tool modules. */
interface ModuleHost {
    val ctx: android.app.Activity
    val appName: String
    val appVersion: String
    /** Storage Access Framework: user picks a file; callback receives its bytes (size-capped) and display name. */
    fun openDocument(onResult: (ByteArray, String) -> Unit)
    /** Storage Access Framework: user picks a destination; content is written there. */
    fun createDocument(suggestedName: String, mime: String, content: () -> ByteArray)
    /** Runs work off the UI thread; result delivered on the UI thread unless cancelled. Returns a cancel handle. */
    fun <T> background(work: (isCancelled: () -> Boolean) -> T, done: (Result<T>) -> Unit): () -> Unit
    fun toast(msg: String)
}

/** One selectable analysis module (a screen in the standalone app or the workbench). */
interface ToolModule {
    val id: String
    val title: String
    fun createView(host: ModuleHost): View
}

@Suppress("unused") fun Uri.short(): String = lastPathSegment ?: toString()
