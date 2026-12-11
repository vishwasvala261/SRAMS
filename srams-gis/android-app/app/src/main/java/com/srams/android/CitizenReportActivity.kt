package com.srams.android

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Bundle
import android.widget.ArrayAdapter
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import com.srams.android.databinding.ActivityReportBinding
import com.srams.gis.contracts.CitizenIssueType
import com.srams.gis.core.GpsLocationReading
import com.srams.gis.core.SramsLocationBridge
import com.srams.gis.sdk.SramsGisApiException
import com.srams.gis.sdk.SramsGisClient
import java.io.ByteArrayOutputStream
import java.io.File
import java.time.Instant
import java.util.concurrent.Executors
import kotlin.math.max

/**
 * Native Citizen Geotagged Road Reporting screen: captures full-resolution camera images via
 * FileProvider or gallery selection, validates WGS84 GPS, compresses JPEGs cleanly, submits
 * multipart reports to SRAMS Flask (`POST /api/v1/reports`), persists local report history, and
 * polls live backend matching/privacy statuses (`GET /api/v1/reports/<id>`).
 */
class CitizenReportActivity : AppCompatActivity() {

    companion object {
        const val EXTRA_LAT = "extra_lat"
        const val EXTRA_LON = "extra_lon"
        const val EXTRA_ACC = "extra_acc"
        const val EXTRA_BEARING = "extra_bearing"
        private const val MAX_IMAGE_DIM_PX = 1920
    }

    private lateinit var binding: ActivityReportBinding
    private lateinit var historyStore: ReportHistoryStore
    private val ioExecutor = Executors.newSingleThreadExecutor()
    private val gisClient: SramsGisClient by lazy { SramsGisClient(BuildConfig.SRAMS_API_BASE_URL) }

    private var reading: GpsLocationReading? = null
    private var selectedJpegBytes: ByteArray? = null
    private var pendingCameraFile: File? = null
    private var pendingCameraUri: Uri? = null

    private val fullCameraLauncher = registerForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { saved: Boolean ->
        val file = pendingCameraFile
        if (!saved || file == null || !file.exists()) return@registerForActivityResult
        processImageUri(Uri.fromFile(file))
    }

    private val galleryPickerLauncher = registerForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri == null) return@registerForActivityResult
        processImageUri(uri)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityReportBinding.inflate(layoutInflater)
        setContentView(binding.root)
        historyStore = ReportHistoryStore(this)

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

        binding.capturePhotoButton.setOnClickListener { launchFullResCamera() }
        binding.pickPhotoButton.setOnClickListener { galleryPickerLauncher.launch("image/*") }
        binding.submitReportButton.setOnClickListener { submitReport(issueTypes) }
        binding.refreshHistoryButton.setOnClickListener { refreshSavedReportStatuses() }
        renderReportHistory()
    }

    private fun launchFullResCamera() {
        val dir = File(cacheDir, "camera").apply { mkdirs() }
        val photoFile = File(dir, "capture_${System.currentTimeMillis()}.jpg")
        val uri = FileProvider.getUriForFile(
            this,
            "${applicationId}.fileprovider",
            photoFile
        )
        pendingCameraFile = photoFile
        pendingCameraUri = uri
        fullCameraLauncher.launch(uri)
    }

    private fun processImageUri(uri: Uri) {
        binding.photoStatusText.text = "Compressing full-resolution photograph..."
        ioExecutor.execute {
            runCatching {
                contentResolver.openInputStream(uri)?.use { stream ->
                    val rawBmp = BitmapFactory.decodeStream(stream)
                        ?: throw IllegalStateException("Unsupported or corrupt image.")
                    val scaled = downscaleBitmap(rawBmp, MAX_IMAGE_DIM_PX)
                    if (scaled !== rawBmp) rawBmp.recycle()
                    val out = ByteArrayOutputStream()
                    scaled.compress(Bitmap.CompressFormat.JPEG, 88, out)
                    scaled.recycle()
                    out.toByteArray()
                } ?: throw IllegalStateException("Unable to open image stream.")
            }.onSuccess { bytes ->
                runOnUiThread {
                    if (bytes.size > SramsGisClient.MAX_IMAGE_UPLOAD_BYTES) {
                        selectedJpegBytes = null
                        binding.photoStatusText.text = "Compressed photo still exceeds 10 MB upload limit."
                    } else {
                        selectedJpegBytes = bytes
                        binding.photoStatusText.text =
                            "Ready to upload (${bytes.size / 1024} KB JPEG). Server strips EXIF & blurs faces/plates."
                    }
                }
            }.onFailure { err ->
                runOnUiThread {
                    binding.photoStatusText.text = "Unable to decode selected image: ${err.message}"
                }
            }
        }
    }

    private fun downscaleBitmap(bitmap: Bitmap, maxDim: Int): Bitmap {
        val longest = max(bitmap.width, bitmap.height)
        if (longest <= maxDim) return bitmap
        val ratio = maxDim.toFloat() / longest.toFloat()
        val w = max(1, (bitmap.width * ratio).toInt())
        val h = max(1, (bitmap.height * ratio).toInt())
        return Bitmap.createScaledBitmap(bitmap, w, h, true)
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
        binding.submissionResultText.text = "Uploading & running damage/privacy pipeline..."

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
                historyStore.saveOrUpdate(
                    SavedCitizenReport(
                        reportId = result.reportId,
                        segmentId = result.segmentId,
                        issueType = result.issueType ?: selectedIssue.wireValue,
                        latitude = currentReading.latitude,
                        longitude = currentReading.longitude,
                        matchingStatus = result.matchingStatus,
                        privacyStatus = result.privacyStatus,
                        submittedAt = capturedIso
                    )
                )
                runOnUiThread {
                    val aiSummary = if (result.aiDetections.isNotEmpty()) {
                        result.aiDetections.joinToString(", ") {
                            "${it.damageType} ${(it.confidence * 100).toInt()}%"
                        }
                    } else {
                        result.aiStatus ?: "none"
                    }
                    binding.submitReportButton.isEnabled = true
                    binding.submissionResultText.text =
                        "Submitted (${result.reportId.take(8)}...) · Match: ${result.matchingStatus} · AI: $aiSummary · Privacy: ${result.privacyStatus}"
                    renderReportHistory()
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

    private fun refreshSavedReportStatuses() {
        val recent = historyStore.listRecent()
        if (recent.isEmpty()) {
            renderReportHistory()
            return
        }
        binding.refreshHistoryButton.isEnabled = false
        ioExecutor.execute {
            recent.take(10).forEach { saved ->
                runCatching {
                    val live = gisClient.fetchCitizenReport(saved.reportId)
                    historyStore.saveOrUpdate(
                        saved.copy(
                            segmentId = live.segmentId,
                            matchingStatus = live.matchingStatus,
                            privacyStatus = live.privacyStatus,
                            submittedAt = live.submittedAt.ifBlank { saved.submittedAt }
                        )
                    )
                }
            }
            runOnUiThread {
                binding.refreshHistoryButton.isEnabled = true
                renderReportHistory()
            }
        }
    }

    private fun renderReportHistory() {
        val recent = historyStore.listRecent()
        if (recent.isEmpty()) {
            binding.reportHistoryText.text = "No previous reports submitted on this device."
            return
        }
        binding.reportHistoryText.text = recent.joinToString("\n\n") { item ->
            val roadTag = item.segmentId?.let { "Road Seg: ${it.take(8)}..." } ?: "Unmatched"
            "${item.reportId.take(8)}... · ${item.issueType ?: "issue"} · $roadTag\nMatch: ${item.matchingStatus} · Privacy: ${item.privacyStatus} · ${item.submittedAt}"
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        ioExecutor.shutdownNow()
    }
}
