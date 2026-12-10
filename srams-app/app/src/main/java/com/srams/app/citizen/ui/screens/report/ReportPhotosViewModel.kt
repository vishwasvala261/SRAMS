package com.srams.app.citizen.ui.screens.report

import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.srams.app.citizen.data.local.ReportDraftStore
import com.srams.app.citizen.util.AppResult
import com.srams.app.citizen.util.ImageProcessor
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.File

data class ReportPhotosUiState(
    val photoPaths: List<String> = emptyList(),
    val isProcessing: Boolean = false,
    val errorMessage: String? = null,
    val cameraPermissionDenied: Boolean = false
) {
    val canAddMore: Boolean get() = photoPaths.size < 3 && !isProcessing
}

class ReportPhotosViewModel(
    private val draftStore: ReportDraftStore,
    private val imageProcessor: ImageProcessor
) : ViewModel() {

    private val _uiState = MutableStateFlow(ReportPhotosUiState())
    val uiState: StateFlow<ReportPhotosUiState> = _uiState.asStateFlow()

    private var pendingCameraFile: File? = null

    init {
        viewModelScope.launch {
            draftStore.photoPathsFlow.collect { paths ->
                _uiState.update { it.copy(photoPaths = paths) }
            }
        }
    }

    fun prepareCameraUri(): Uri {
        val (file, uri) = imageProcessor.createCameraTempFile()
        pendingCameraFile = file
        _uiState.update { it.copy(errorMessage = null, cameraPermissionDenied = false) }
        return uri
    }

    fun onCameraResult(success: Boolean, uri: Uri?) {
        val tempFile = pendingCameraFile
        pendingCameraFile = null
        if (!success || uri == null) {
            tempFile?.delete()
            return
        }
        processUris(listOf(uri), deleteTempFile = tempFile)
    }

    fun onGalleryUrisPicked(uris: List<Uri>) {
        if (uris.isEmpty()) return
        val remaining = (3 - _uiState.value.photoPaths.size).coerceAtLeast(0)
        if (remaining == 0) return
        processUris(uris.take(remaining), deleteTempFile = null)
    }

    fun onCameraPermissionDenied() {
        _uiState.update {
            it.copy(
                cameraPermissionDenied = true,
                errorMessage = "Camera permission was denied. You can still add photos from your gallery."
            )
        }
    }

    fun removePhoto(path: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(errorMessage = null) }
            draftStore.removePhotoPath(path)
        }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }

    /**
     * Cleanup hook for draft discard or after Stage 6 report submission.
     */
    fun discardDraftPhotos() {
        viewModelScope.launch {
            draftStore.clearDraftPhotos()
        }
    }

    private fun processUris(uris: List<Uri>, deleteTempFile: File?) {
        viewModelScope.launch {
            _uiState.update { it.copy(isProcessing = true, errorMessage = null) }
            var firstError: String? = null
            for (uri in uris) {
                if (_uiState.value.photoPaths.size >= 3) break
                when (val result = imageProcessor.processUri(uri)) {
                    is AppResult.Success -> draftStore.addPhotoPath(result.data)
                    is AppResult.Error -> if (firstError == null) firstError = result.message
                }
            }
            deleteTempFile?.delete()
            _uiState.update { it.copy(isProcessing = false, errorMessage = firstError) }
        }
    }
}
