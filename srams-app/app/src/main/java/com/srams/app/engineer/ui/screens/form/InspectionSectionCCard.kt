package com.srams.app.engineer.ui.screens.form

import android.Manifest
import android.content.pm.PackageManager
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.PhotoCamera
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedIconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import coil.compose.AsyncImage
import com.srams.app.engineer.data.mock.InspectionFormState
import com.srams.app.engineer.data.mock.InspectionOptions
import com.srams.app.engineer.util.EngineerPhotoProcessor
import com.srams.app.engineer.util.PhotoProcessResult
import kotlinx.coroutines.launch
import java.io.File

// Website source: src/components/engineer/inspections/InspectionPhotoUploader.jsx lines 105-268
@Composable
fun InspectionSectionCCard(
    state: InspectionFormState,
    onPhotoAdded: (path: String, fileName: String, sizeLabel: String) -> Unit,
    onPhotoError: (String) -> Unit,
    onRemovePhoto: (String) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val processor = remember(context) { EngineerPhotoProcessor(context.applicationContext) }
    var pendingCameraUri by remember { mutableStateOf<Uri?>(null) }

    val uploadedCount = state.backendPhotoCount
    val totalAttached = state.photographs.size
    val minPhotos = InspectionOptions.MIN_INSPECTION_PHOTOS
    val maxPhotos = InspectionOptions.MAX_INSPECTION_PHOTOS
    val requirementMet = uploadedCount >= minPhotos
    val remaining = (minPhotos - uploadedCount).coerceAtLeast(0)

    val reqCopy = if (requirementMet) {
        "Minimum $minPhotos-photograph requirement met. You may add up to $maxPhotos photographs or proceed to the next section."
    } else {
        "$remaining more photograph${if (remaining > 1) "s" else ""} required to continue (incomplete drafts can still be saved anytime)."
    }

    fun handleUris(uris: List<Uri>) {
        if (uris.isEmpty()) return
        if (totalAttached + uris.size > maxPhotos) {
            onPhotoError("Maximum $maxPhotos photographs can be attached to an inspection.")
            return
        }
        scope.launch {
            uris.forEach { uri ->
                when (val res = processor.processUri(uri)) {
                    is PhotoProcessResult.Success -> onPhotoAdded(res.path, res.fileName, res.sizeLabel)
                    is PhotoProcessResult.Error -> onPhotoError(res.message)
                }
            }
        }
    }

    val galleryLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.PickMultipleVisualMedia(maxPhotos)
    ) { uris -> handleUris(uris) }

    val cameraLauncher = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok ->
        val uri = pendingCameraUri
        pendingCameraUri = null
        if (ok && uri != null) handleUris(listOf(uri))
    }

    fun launchCamera() {
        val (_, uri) = processor.createCameraTempFile()
        pendingCameraUri = uri
        cameraLauncher.launch(uri)
    }

    val permissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) {
            launchCamera()
        } else {
            // TODO: Camera permission-denial message pending confirmation from website team.
            galleryLauncher.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
        }
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(
                text = "$uploadedCount / $minPhotos photographs uploaded",
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.primary
            )
            Text(text = reqCopy, style = MaterialTheme.typography.bodyMedium)
            Text(
                text = "Only JPG, JPEG, PNG, and WEBP photographs are supported. Each photograph must be 5 MB or smaller.",
                style = MaterialTheme.typography.labelSmall
            )

            // Website source: src/components/engineer/inspections/InspectionPhotoUploader.jsx lines 173-174
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(
                    onClick = {
                        galleryLauncher.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                    },
                    enabled = totalAttached < maxPhotos,
                    modifier = Modifier.weight(1f).height(48.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary
                    )
                ) {
                    Text("Add more road photographs", color = MaterialTheme.colorScheme.onPrimary)
                }

                // TODO: Camera button label pending confirmation from website team.
                OutlinedIconButton(
                    onClick = {
                        val granted = ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) ==
                            PackageManager.PERMISSION_GRANTED
                        if (granted) launchCamera() else permissionLauncher.launch(Manifest.permission.CAMERA)
                    },
                    enabled = totalAttached < maxPhotos,
                    modifier = Modifier.size(48.dp)
                ) {
                    Icon(Icons.Outlined.PhotoCamera, contentDescription = null)
                }
            }

            state.fieldErrors["photographs"]?.let { errorMsg ->
                Text(text = errorMsg, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.error)
            }

            state.photographs.forEach { photo ->
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    if (photo.localPath != null) {
                        AsyncImage(
                            model = File(photo.localPath),
                            contentDescription = photo.fileName,
                            contentScale = ContentScale.Crop,
                            modifier = Modifier.size(48.dp).clip(MaterialTheme.shapes.small)
                        )
                    } else {
                        Icon(Icons.Outlined.PhotoCamera, contentDescription = null, modifier = Modifier.size(48.dp))
                    }
                    Column(modifier = Modifier.weight(1f)) {
                        Text(photo.fileName, style = MaterialTheme.typography.bodyLarge)
                        Text(photo.fileSizeLabel, style = MaterialTheme.typography.labelSmall)
                    }
                    IconButton(onClick = { onRemovePhoto(photo.photoId) }) {
                        Icon(Icons.Outlined.Delete, contentDescription = "Remove")
                    }
                }
            }
        }
    }
}
