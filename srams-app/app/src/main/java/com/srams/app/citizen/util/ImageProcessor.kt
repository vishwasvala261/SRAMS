package com.srams.app.citizen.util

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
import java.util.UUID
import kotlin.math.max
import kotlin.math.roundToInt

private const val MAX_DIMENSION_PX = 1600
private const val MAX_BYTES = 2 * 1024 * 1024
private val ALLOWED_MIME_TYPES = setOf("image/jpeg", "image/png")

class ImageProcessor(private val appContext: Context) {

    fun createCameraTempFile(): Pair<File, Uri> {
        val dir = File(appContext.cacheDir, "camera_temp").apply { mkdirs() }
        val file = File(dir, "cam_${UUID.randomUUID()}.jpg")
        val uri = FileProvider.getUriForFile(
            appContext,
            "${appContext.packageName}.fileprovider",
            file
        )
        return file to uri
    }

    suspend fun processUri(sourceUri: Uri): AppResult<String> = withContext(Dispatchers.IO) {
        val resolver = appContext.contentResolver
        val declaredMime = resolver.getType(sourceUri)?.lowercase()
        if (declaredMime != null && declaredMime !in ALLOWED_MIME_TYPES) {
            return@withContext AppResult.Error("Only JPEG and PNG photos are supported.")
        }

        val orientation = readOrientation(sourceUri)
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        resolver.openInputStream(sourceUri)?.use { BitmapFactory.decodeStream(it, null, bounds) }

        val actualMime = bounds.outMimeType?.lowercase()
        if (actualMime !in ALLOWED_MIME_TYPES || bounds.outWidth <= 0 || bounds.outHeight <= 0) {
            return@withContext AppResult.Error("Only JPEG and PNG photos are supported.")
        }

        val decodeOpts = BitmapFactory.Options().apply {
            inSampleSize = calculateInSampleSize(bounds.outWidth, bounds.outHeight)
        }
        val decoded = resolver.openInputStream(sourceUri)?.use {
            BitmapFactory.decodeStream(it, null, decodeOpts)
        } ?: return@withContext AppResult.Error("Could not read the selected photo. Please try another.")

        val scaled = scaleToMaxSide(decoded)
        if (scaled !== decoded) decoded.recycle()

        val outDir = File(appContext.cacheDir, "report_photos").apply { mkdirs() }
        val outFile = File(outDir, "photo_${UUID.randomUUID()}.jpg")
        val saved = compressUnderLimit(scaled, outFile)
        scaled.recycle()

        if (!saved) {
            outFile.delete()
            return@withContext AppResult.Error("Photo is still larger than 2 MB. Please choose a smaller image.")
        }

        preserveOnlyOrientation(outFile, orientation)
        AppResult.Success(outFile.absolutePath)
    }

    private fun readOrientation(uri: Uri): Int = runCatching {
        appContext.contentResolver.openInputStream(uri)?.use { stream ->
            ExifInterface(stream).getAttributeInt(
                ExifInterface.TAG_ORIENTATION,
                ExifInterface.ORIENTATION_NORMAL
            )
        } ?: ExifInterface.ORIENTATION_NORMAL
    }.getOrDefault(ExifInterface.ORIENTATION_NORMAL)

    private fun preserveOnlyOrientation(outFile: File, orientation: Int) {
        if (orientation != ExifInterface.ORIENTATION_NORMAL &&
            orientation != ExifInterface.ORIENTATION_UNDEFINED
        ) {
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
        while (max(width / sample, height / sample) > MAX_DIMENSION_PX * 2) {
            sample *= 2
        }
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
            FileOutputStream(outFile).use { out ->
                bitmap.compress(Bitmap.CompressFormat.JPEG, quality, out)
            }
            if (outFile.length() <= MAX_BYTES) return true
        }
        return false
    }
}
