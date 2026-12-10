package com.srams.android

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Bundle
import android.widget.ArrayAdapter
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import com.srams.android.databinding.ActivityReportBinding
import com.srams.gis.contracts.CitizenIssueType
import com.srams.gis.core.GpsLocationReading
import com.srams.gis.core.SramsLocationBridge
import com.srams.gis.sdk.SramsGisApiException
import com.srams.gis.sdk.SramsGisClient
import java.io.ByteArrayOutputStream
import java.time.Instant
import java.util.concurrent.Executors

/**
 * Native Citizen Geotagged Road Reporting screen: captures/selects evidence photos, validates WGS84 GPS,
 * enforces client-side size caps, and submits multipart reports to SRAMS Flask (`POST /api/v1/reports`).
 */
class CitizenReportActivity : AppCompatActivity() {

    companion object {
        const val EXTRA_LAT = "extra_lat"
        const val EXTRA_LON = "extra_lon"
        const val EXTRA_ACC = "extra_acc"
        const val EXTRA_BEARING = "extra_bearing"
    }

    private lateinit var binding: ActivityReportBinding
    private val ioExecutor = Executors.newSingleThreadExecutor()
    private val gisClient: SramsGisClient by lazy { SramsGisClient(BuildConfig.SRAMS_API_BASE_URL) }

    private var reading: GpsLocationReading? = null
    private var selectedJpegBytes: ByteArray? = null

    private val cameraPreviewLauncher = registerForActivityResult(
        ActivityResultContracts.TakePicturePreview()
    ) { bitmap: Bitmap? ->
        if (bitmap == null) return@registerForActivityResult
        encodeBitmap(bitmap)
    }

    private val galleryPickerLauncher = registerForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri == null) return@registerForActivityResult
        ioExecutor.execute {
            runCatching {
                contentResolver.openInputStream(uri)?.use { stream ->
                    val bmp = BitmapFactory.decodeStream(stream)
                    if (bmp != null) {
                        runOnUiThread { encodeBitmap(bmp) }
                    }
                }
            }.onFailure { err ->
                runOnUiThread {
                    binding.photoStatusText.text = "Unable to decode selected image: ${err.message}"
                }
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityReportBinding.inflate(layoutInflater)
        setContentView(binding.root)

        if (intent.hasExtra(EXTRA_LAT) && intent.hasExtra(EXTRA_LON)) {
            val lat = intent.getDoubleExtra(EXTRA_LAT, Double.NaN)
            val lon = intent.getDoubleExtra(EXTRA_LON, Double.NaN)
            val acc = if (intent.hasExtra(EXTRA_ACC)) intent.getDoubleExtra(EXTRA_ACC, 10.0) else null
            val bearing = if (intent.hasExtra(EXTRA_BEARING)) intent.getDoubleExtra(EXTRA_BEARING, 0.0) else null
            if (!lat.isNaN() && !lon.isNaN()) {
                reading = GpsLocationReading(lat, lon, acc, bearing)
            }
        }

        val currentReading = reading
        binding.gpsSummaryText.text = if (currentReading != null) {
            "Location: ${"%.5f".format(currentReading.latitude)}, ${"%.5f".format(currentReading.longitude)} (±${currentReading.accuracyMeters?.toInt() ?: 0} m)"
        } else {
            "GPS location unavailable. Enable location or select a point on the map before submitting."
        }

        val issueTypes = CitizenIssueType.entries
        binding.issueTypeSpinner.adapter = ArrayAdapter(
            this,
            android.R.layout.simple_spinner_dropdown_item,
            issueTypes.map { it.displayLabel }
        )

        binding.capturePhotoButton.setOnClickListener { cameraPreviewLauncher.launch(null) }
        binding.pickPhotoButton.setOnClickListener { galleryPickerLauncher.launch("image/*") }
        binding.submitReportButton.setOnClickListener { submitReport(issueTypes) }
    }

    private fun encodeBitmap(bitmap: Bitmap) {
        val out = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.JPEG, 88, out)
        val bytes = out.toByteArray()
        if (bytes.size > SramsGisClient.MAX_IMAGE_UPLOAD_BYTES) {
            selectedJpegBytes = null
            binding.photoStatusText.text = "Compressed photo still exceeds 10 MB upload limit."
            return
        }
        selectedJpegBytes = bytes
        binding.photoStatusText.text =
            "Ready to upload (${bytes.size / 1024} KB JPEG). Server strips EXIF & blurs faces/plates."
    }

    private fun submitReport(issueTypes: List<CitizenIssueType>) {
        val currentReading = reading
        if (currentReading == null) {
            binding.submissionResultText.text = "GPS coordinates are required before submitting a citizen report."
            return
        }
        if (!SramsLocationBridge.isUsableForRoadMatch(currentReading, maxAccuracyM = 150.0)) {
            binding.submissionResultText.text = "Invalid WGS84 GPS coordinates or excessive accuracy error."
            return
        }
        val selectedIssue = issueTypes[binding.issueTypeSpinner.selectedItemPosition]
        val notes = binding.descriptionInput.text.toString().trim()
        val capturedIso = Instant.now().toString()
        binding.submitReportButton.isEnabled = false
        binding.submissionResultText.text = "Uploading & running privacy redaction..."

        ioExecutor.execute {
            runCatching {
                gisClient.submitCitizenReport(
                    latitude = currentReading.latitude,
                    longitude = currentReading.longitude,
                    locationAccuracyM = currentReading.accuracyMeters,
                    cameraBearingDeg = currentReading.bearingDegrees,
                    capturedAt = capturedIso,
                    issueType = selectedIssue,
                    description = notes,
                    imageJpegBytes = selectedJpegBytes
                )
            }.onSuccess { result ->
                runOnUiThread {
                    binding.submitReportButton.isEnabled = true
                    binding.submissionResultText.text =
                        "Submitted (${result.reportId.take(8)}...) · Match: ${result.matchingStatus} · Privacy: ${result.privacyStatus} · Faces blurred: ${result.facesDetected}, Plates blurred: ${result.platesDetected}"
                }
            }.onFailure { err ->
                runOnUiThread {
                    binding.submitReportButton.isEnabled = true
                    binding.submissionResultText.text = when (err) {
                        is SramsGisApiException -> "Server error [${err.errorDetail.code}]: ${err.errorDetail.message}"
                        else -> "Network/upload failed cleanly (${err.message}). Safe to retry."
                    }
                }
            }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        ioExecutor.shutdownNow()
    }
}
