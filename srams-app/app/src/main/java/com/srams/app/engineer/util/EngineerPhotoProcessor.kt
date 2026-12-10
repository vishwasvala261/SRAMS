package com.srams.app.engineer.util

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.ExifInterface
import android.net.Uri
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream
import java.util.Locale
import java.util.UUID
import kotlin.math.max
import kotlin.math.roundToInt

private const val MAX_DIMENSION_PX = 1600
private const val MAX_BYTES = 5L * 1024L * 1024L
private val ALLOWED_MIME_TYPES = setOf("image/jpeg", "image/png", "image/webp")

sealed interface PhotoProcessResult {
    data class Success(val path: String, val fileName: String, val sizeLabel: String) : PhotoProcessResult
    data class Error(val message: String) : PhotoProcessResult
}

// Website source: src/components/engineer/inspections/inspectionOptions.js lines 3-4, 340-361
class EngineerPhotoProcessor(private val appContext: Context) {

    fun createCameraTempFile(): Pair<File, Uri> {
        val dir = File(appContext.cacheDir, "camera_temp").apply { mkdirs() }
        val file = File(dir, "cam_${UUID.randomUUID()}.jpg")
        val uri = FileProvider.getUriForFile(appContext, "${appContext.packageName}.fileprovider", file)
        return file to uri
    }

    suspend fun processUri(sourceUri: Uri): PhotoProcessResult = withContext(Dispatchers.IO) {
        val resolver = appContext.contentResolver
        val declaredMime = resolver.getType(sourceUri)?.lowercase(Locale.ROOT)
        if (declaredMime != null && declaredMime !in ALLOWED_MIME_TYPES) {
            return@withContext PhotoProcessResult.Error("Only JPG, JPEG, PNG, and WEBP photographs are supported.")
        }

        val orientation = readOrientation(sourceUri)
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        resolver.openInputStream(sourceUri)?.use { BitmapFactory.decodeStream(it, null, bounds) }

        val actualMime = bounds.outMimeType?.lowercase(Locale.ROOT)
        if (actualMime !in ALLOWED_MIME_TYPES || bounds.outWidth <= 0 || bounds.outHeight <= 0) {
            return@withContext PhotoProcessResult.Error("Only JPG, JPEG, PNG, and WEBP photographs are supported.")
        }

        val decodeOpts = BitmapFactory.Options().apply {
            inSampleSize = calculateInSampleSize(bounds.outWidth, bounds.outHeight)
        }
        val decoded = resolver.openInputStream(sourceUri)?.use {
            BitmapFactory.decodeStream(it, null, decodeOpts)
        } ?: return@withContext PhotoProcessResult.Error("Selected image file appears empty.")

        val scaled = scaleToMaxSide(decoded)
        if (scaled !== decoded) decoded.recycle()

        val outDir = File(appContext.cacheDir, "inspection_photos").apply { mkdirs() }
        val fileName = "insp_${UUID.randomUUID().toString().take(8)}.jpg"
        val outFile = File(outDir, fileName)
        val saved = compressUnderLimit(scaled, outFile)
        scaled.recycle()

        if (!saved) {
            outFile.delete()
            return@withContext PhotoProcessResult.Error("Each photograph must be 5 MB or smaller.")
        }

        preserveOnlyOrientation(outFile, orientation)
        PhotoProcessResult.Success(outFile.absolutePath, fileName, formatSize(outFile.length()))
    }

    private fun readOrientation(uri: Uri): Int = runCatching {
        appContext.contentResolver.openInputStream(uri)?.use { stream ->
            ExifInterface(stream).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)
        } ?: ExifInterface.ORIENTATION_NORMAL
    }.getOrDefault(ExifInterface.ORIENTATION_NORMAL)

    private fun preserveOnlyOrientation(outFile: File, orientation: Int) {
        if (orientation != ExifInterface.ORIENTATION_NORMAL && orientation != ExifInterface.ORIENTATION_UNDEFINED) {
            runCatching {
                ExifInterface(outFile.absolutePath).apply {
                    setAttribute(ExifInterface.TAG_ORIENTATION, orientation.toString())
                    saveAttributes()
                }
            }
        }
    }

    private fun calculateInSampleSize(width: Int, height: Int): Int {
        var sample = 1
        while (max(width / sample, height / sample) > MAX_DIMENSION_PX * 2) sample *= 2
        return sample
    }

    private fun scaleToMaxSide(bitmap: Bitmap): Bitmap {
        val longest = max(bitmap.width, bitmap.height)
        if (longest <= MAX_DIMENSION_PX) return bitmap
        val ratio = MAX_DIMENSION_PX.toFloat() / longest.toFloat()
        val targetW = (bitmap.width * ratio).roundToInt().coerceAtLeast(1)
        val targetH = (bitmap.height * ratio).roundToInt().coerceAtLeast(1)
        return Bitmap.createScaledBitmap(bitmap, targetW, targetH, true)
    }

    private fun compressUnderLimit(bitmap: Bitmap, outFile: File): Boolean {
        for (quality in listOf(80, 70, 60, 50)) {
            FileOutputStream(outFile).use { bitmap.compress(Bitmap.CompressFormat.JPEG, quality, it) }
            if (outFile.length() <= MAX_BYTES) return true
        }
        return false
    }

    private fun formatSize(bytes: Long): String = when {
        bytes < 1024L -> "$bytes B"
        bytes < 1024L * 1024L -> String.format(Locale.US, "%.1f KB", bytes / 1024.0)
        else -> String.format(Locale.US, "%.2f MB", bytes / (1024.0 * 1024.0))
    }
}
