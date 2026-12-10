package com.srams.app.engineer.ui.screens.detail

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.PhotoCamera
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionDetailPhoto

// Website source: src/components/inspections/InspectionDetailReport.jsx lines 9-168, 455-481
@Composable
fun DetailPhotoSection(photos: List<InspectionDetailPhoto>) {
    var activeIndex by remember { mutableStateOf<Int?>(null) }
    val countLabel = if (photos.size == 1) "Photograph" else "Photographs"

    DetailSectionCard(tag = "Section C", title = "Photographic Evidence (${photos.size} $countLabel)") {
        if (photos.isEmpty()) {
            Text(
                text = "No photographs attached to this inspection.",
                style = MaterialTheme.typography.bodyMedium
            )
        } else {
            LazyRow(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                itemsIndexed(photos, key = { _, p -> p.photoId }) { index, photo ->
                    Card(
                        modifier = Modifier
                            .width(160.dp)
                            .clickable { activeIndex = index },
                        shape = MaterialTheme.shapes.medium,
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)
                    ) {
                        Column(modifier = Modifier.padding(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .height(96.dp)
                                    .background(MaterialTheme.colorScheme.primaryContainer, MaterialTheme.shapes.small),
                                contentAlignment = Alignment.Center
                            ) {
                                Icon(
                                    imageVector = Icons.Outlined.PhotoCamera,
                                    contentDescription = "Road inspection photograph ${index + 1}: ${photo.originalFilename}",
                                    tint = MaterialTheme.colorScheme.primary,
                                    modifier = Modifier.size(32.dp)
                                )
                            }
                            // Website source: src/components/inspections/InspectionDetailReport.jsx lines 46, 50
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text(text = "#${index + 1}", style = MaterialTheme.typography.labelSmall)
                                Text(text = "Preview", style = MaterialTheme.typography.labelSmall)
                            }
                            Text(text = photo.originalFilename, style = MaterialTheme.typography.labelLarge, maxLines = 1)
                            Text(
                                text = "${photo.width} × ${photo.height} px • ${photo.fileSizeLabel}",
                                style = MaterialTheme.typography.labelSmall
                            )
                        }
                    }
                }
            }
        }
    }

    activeIndex?.let { idx ->
        val photo = photos.getOrNull(idx) ?: return@let
        AlertDialog(
            onDismissRequest = { activeIndex = null },
            title = { Text("Photograph ${idx + 1} of ${photos.size}") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(photo.originalFilename, style = MaterialTheme.typography.titleMedium)
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(180.dp)
                            .background(MaterialTheme.colorScheme.primaryContainer, MaterialTheme.shapes.medium),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.PhotoCamera,
                            contentDescription = "Full preview ${idx + 1}: ${photo.originalFilename}",
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(56.dp)
                        )
                    }
                    Text(
                        text = "${photo.width} × ${photo.height} px • ${photo.fileSizeLabel} • Uploaded ${photo.uploadedAt}",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        OutlinedButton(onClick = { activeIndex = idx - 1 }, enabled = idx > 0) {
                            Text("Previous")
                        }
                        OutlinedButton(onClick = { activeIndex = idx + 1 }, enabled = idx < photos.lastIndex) {
                            Text("Next")
                        }
                    }
                }
            },
            // Website source: src/components/inspections/InspectionDetailReport.jsx line 113
            confirmButton = {
                IconButton(onClick = { activeIndex = null }) {
                    Icon(Icons.Outlined.Close, contentDescription = "Close photograph preview")
                }
            }
        )
    }
}
