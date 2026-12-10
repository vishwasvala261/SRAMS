package com.srams.app.engineer.ui.screens.form

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CalendarMonth
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionFormState
import com.srams.app.engineer.data.mock.InspectionOptions
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

// Website source: src/pages/engineer/NewInspection.jsx lines 1281-1372
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InspectionSectionFCard(
    state: InspectionFormState,
    onActionChange: (String) -> Unit,
    onOtherActionChange: (String) -> Unit,
    onDeadlineChange: (String) -> Unit,
    onRemarksChange: (String) -> Unit
) {
    var expanded by remember { mutableStateOf(false) }
    var showDatePicker by remember { mutableStateOf(false) }
    val noMaintenance = state.proposedMaintenanceAction == "No Maintenance Required"

    val minDateMillis = remember(state.inspectionDate) {
        runCatching {
            LocalDate.parse(state.inspectionDate).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()
        }.getOrNull()
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            ExposedDropdownMenuBox(
                expanded = expanded,
                onExpandedChange = { expanded = !expanded }
            ) {
                OutlinedTextField(
                    value = state.proposedMaintenanceAction,
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Proposed Maintenance Action (Select One) *") },
                    placeholder = { Text("Select recommended action") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
                    isError = state.fieldErrors.containsKey("proposed_maintenance_action"),
                    supportingText = state.fieldErrors["proposed_maintenance_action"]?.let { m -> { Text(m) } },
                    modifier = Modifier.menuAnchor().fillMaxWidth()
                )
                ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                    InspectionOptions.MAINTENANCE_ACTION_OPTIONS.forEach { action ->
                        DropdownMenuItem(
                            text = { Text(action) },
                            onClick = {
                                onActionChange(action)
                                expanded = false
                            }
                        )
                    }
                }
            }

            if (state.proposedMaintenanceAction == "Other (Specify)") {
                OutlinedTextField(
                    value = state.otherMaintenanceAction,
                    onValueChange = { if (it.length <= 150) onOtherActionChange(it) },
                    label = { Text("Specify Maintenance Action *") },
                    placeholder = { Text("Enter recommended engineering intervention") },
                    isError = state.fieldErrors.containsKey("other_maintenance_action"),
                    supportingText = state.fieldErrors["other_maintenance_action"]?.let { m -> { Text(m) } },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
            }

            if (!noMaintenance) {
                Box(modifier = Modifier.fillMaxWidth()) {
                    // Website source: src/pages/engineer/NewInspection.jsx line 1319
                    OutlinedTextField(
                        value = state.proposedMaintenanceDeadline,
                        onValueChange = {},
                        readOnly = true,
                        label = { Text("Proposed Maintenance Deadline *") },
                        trailingIcon = {
                            IconButton(onClick = { showDatePicker = true }) {
                                Icon(Icons.Outlined.CalendarMonth, contentDescription = "Select date")
                            }
                        },
                        isError = state.fieldErrors.containsKey("proposed_maintenance_deadline"),
                        supportingText = state.fieldErrors["proposed_maintenance_deadline"]?.let { m -> { Text(m) } },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Box(
                        modifier = Modifier
                            .matchParentSize()
                            .clickable { showDatePicker = true }
                    )
                }
            }

            OutlinedTextField(
                value = state.maintenanceRemarks,
                onValueChange = { if (it.length <= 2000) onRemarksChange(it) },
                label = { Text("Maintenance Remarks (Optional)") },
                placeholder = { Text("Material recommendations, traffic management notes, or execution sequence") },
                minLines = 3,
                modifier = Modifier.fillMaxWidth()
            )
        }
    }

    if (showDatePicker) {
        val initialMillis = remember(state.proposedMaintenanceDeadline, minDateMillis) {
            runCatching {
                LocalDate.parse(state.proposedMaintenanceDeadline).atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()
            }.getOrNull() ?: minDateMillis
        }
        val datePickerState = rememberDatePickerState(
            initialSelectedDateMillis = initialMillis,
            selectableDates = object : SelectableDates {
                override fun isSelectableDate(utcTimeMillis: Long): Boolean {
                    return minDateMillis == null || utcTimeMillis >= minDateMillis
                }
            }
        )
        DatePickerDialog(
            onDismissRequest = { showDatePicker = false },
            confirmButton = {
                TextButton(
                    onClick = {
                        datePickerState.selectedDateMillis?.let { millis ->
                            val picked = Instant.ofEpochMilli(millis).atZone(ZoneOffset.UTC).toLocalDate().toString()
                            onDeadlineChange(picked)
                        }
                        showDatePicker = false
                    }
                ) { Text("OK") }
            },
            dismissButton = {
                TextButton(onClick = { showDatePicker = false }) { Text("Cancel") }
            }
        ) {
            DatePicker(state = datePickerState)
        }
    }
}
