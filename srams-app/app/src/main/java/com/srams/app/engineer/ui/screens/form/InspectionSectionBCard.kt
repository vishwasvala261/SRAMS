package com.srams.app.engineer.ui.screens.form

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionFormState

// Website source: src/pages/engineer/NewInspection.jsx lines 876-983
@Composable
fun InspectionSectionBCard(
    state: InspectionFormState,
    onRoadIdChange: (String) -> Unit,
    onRoadNameChange: (String) -> Unit,
    onRoadLocationChange: (String) -> Unit,
    onAdditionalLocationChange: (String) -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            if (state.isAssignedMode && !state.assignmentId.isNullOrBlank()) {
                Text(
                    text = "Road details are prefilled from assignment ${state.assignmentId}. To adjust scheduled road details, update the assignment from My Inspections.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.primary
                )
            }

            OutlinedTextField(
                value = state.roadId,
                onValueChange = { if (it.length <= 64) onRoadIdChange(it) },
                enabled = !state.isAssignedMode,
                label = { Text("Road ID *") },
                placeholder = { Text("e.g. MH-PUN-RD-104") },
                isError = state.fieldErrors.containsKey("road_id"),
                supportingText = state.fieldErrors["road_id"]?.let { msg -> { Text(msg) } },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )

            OutlinedTextField(
                value = state.roadName,
                onValueChange = onRoadNameChange,
                enabled = !state.isAssignedMode,
                label = { Text("Road Name (Optional)") },
                placeholder = { Text("Enter road or stretch name if known") },
                isError = state.fieldErrors.containsKey("road_name"),
                supportingText = state.fieldErrors["road_name"]?.let { msg -> { Text(msg) } },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )

            OutlinedTextField(
                value = state.roadLocation,
                onValueChange = onRoadLocationChange,
                enabled = !state.isAssignedMode,
                label = { Text("Road Location *") },
                placeholder = { Text("Enter ward, street intersection, kilometer marker, or stretch location") },
                isError = state.fieldErrors.containsKey("road_location"),
                supportingText = state.fieldErrors["road_location"]?.let { msg -> { Text(msg) } },
                modifier = Modifier.fillMaxWidth()
            )

            OutlinedTextField(
                value = state.additionalLocationDetails,
                onValueChange = { if (it.length <= 500) onAdditionalLocationChange(it) },
                label = { Text("Additional Location Details (Optional)") },
                placeholder = { Text("Nearest landmark, carriageway side, bridge/culvert approach, or segment boundary") },
                minLines = 3,
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}
