package com.srams.app.citizen.ui.screens.report

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.srams.app.citizen.ui.components.PrimaryButton
import com.srams.app.citizen.util.Validators

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ReportReviewScreen(
    viewModel: ReportFormViewModel,
    onBack: () -> Unit,
    onEditDepartment: () -> Unit,
    onEditPhotos: () -> Unit,
    onEditDetails: () -> Unit,
    onEditLocation: () -> Unit
) {
    val draft by viewModel.draft.collectAsStateWithLifecycle()
    val validationErrors = Validators.reviewValidationErrors(draft)

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Step 4 of 4: Review") },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background
                ),
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Rounded.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(20.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            ReviewSection(
                "Department",
                draft.departmentName ?: "Not selected yet (Stage 6)",
                onEditDepartment
            )
            ReviewSection(
                "Photos",
                "${draft.photoPaths.size} photo(s) attached",
                onEditPhotos
            )
            ReviewSection(
                "Problem details",
                listOfNotNull(
                    draft.problemType?.label,
                    draft.problemDuration?.label,
                    draft.description.ifBlank { "No extra description" }
                ).joinToString("\n"),
                onEditDetails
            )
            ReviewSection(
                "Location",
                if (draft.latitude != null && draft.longitude != null) {
                    "Lat ${"%.5f".format(draft.latitude)}, Lon ${"%.5f".format(draft.longitude)} (${draft.locationSource ?: "unknown"})"
                } else {
                    "Not set"
                },
                onEditLocation
            )

            Text(
                text = "Draft ID: ${draft.reportUuid.ifBlank { "Generating..." }}",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Card(
                shape = MaterialTheme.shapes.medium,
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("Share contact details", style = MaterialTheme.typography.titleMedium)
                        Text(
                            text = "Optional: allow the department to call for follow-up.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    Switch(
                        checked = draft.shareContact,
                        onCheckedChange = viewModel::onShareContactChanged
                    )
                }
            }

            if (validationErrors.isNotEmpty()) {
                Card(
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)
                ) {
                    Text(
                        text = validationErrors.joinToString("\n"),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onErrorContainer,
                        modifier = Modifier.padding(14.dp)
                    )
                }
            }

            PrimaryButton(
                text = "Submission available in the next stage",
                enabled = false,
                onClick = {}
            )
        }
    }
}

@Composable
private fun ReviewSection(
    title: String,
    value: String,
    onEdit: () -> Unit
) {
    Card(
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.Top
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(text = value, style = MaterialTheme.typography.bodyLarge)
            }
            TextButton(onClick = onEdit) {
                Text("Edit")
            }
        }
    }
}
