package com.srams.app.engineer.ui.screens.form

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.engineer.data.mock.InspectionFormState
import com.srams.app.engineer.data.mock.InspectionOptions

// Website source: src/pages/engineer/NewInspection.jsx lines 1000-1145
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun InspectionSectionDCard(
    state: InspectionFormState,
    onDamagePresentChange: (Boolean) -> Unit,
    onToggleDamageType: (String) -> Unit,
    onOtherDamageChange: (String) -> Unit,
    onSeverityChange: (String) -> Unit,
    onRemarksChange: (String) -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Is Damage Present? *", style = MaterialTheme.typography.titleMedium)

            listOf(
                Triple(true, "Yes — Damage Observed", "Potholes, cracks, rutting, or surface wear present"),
                Triple(false, "No — Intact Surface", "No visible structural or pavement distress observed")
            ).forEach { (value, title, sub) ->
                val selected = state.isDamagePresent == value
                Card(
                    modifier = Modifier.fillMaxWidth().clickable { onDamagePresentChange(value) },
                    border = BorderStroke(
                        1.dp,
                        if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
                    ),
                    colors = CardDefaults.cardColors(
                        containerColor = if (selected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface
                    )
                ) {
                    Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        RadioButton(selected = selected, onClick = { onDamagePresentChange(value) })
                        Column {
                            Text(title, style = MaterialTheme.typography.labelLarge)
                            Text(sub, style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }
            }
            state.fieldErrors["is_damage_present"]?.let {
                Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
            }

            if (state.isDamagePresent == true) {
                Text("Damage Type (Select all applicable) *", style = MaterialTheme.typography.titleMedium)
                InspectionOptions.DAMAGE_TYPE_OPTIONS.forEach { type ->
                    Row(
                        modifier = Modifier.fillMaxWidth().clickable { onToggleDamageType(type) },
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Checkbox(checked = state.damageTypes.contains(type), onCheckedChange = { onToggleDamageType(type) })
                        Text(type, style = MaterialTheme.typography.bodyLarge)
                    }
                }
                state.fieldErrors["damage_types"]?.let {
                    Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
                }

                if (state.damageTypes.contains("Other")) {
                    OutlinedTextField(
                        value = state.otherDamageType,
                        onValueChange = { if (it.length <= 150) onOtherDamageChange(it) },
                        label = { Text("Specify Other Damage Type *") },
                        placeholder = { Text("Describe observed damage type") },
                        isError = state.fieldErrors.containsKey("other_damage_type"),
                        supportingText = state.fieldErrors["other_damage_type"]?.let { m -> { Text(m) } },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                }

                Text("Overall Damage Severity (One overall rating) *", style = MaterialTheme.typography.titleMedium)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    InspectionOptions.DAMAGE_SEVERITY_OPTIONS.forEach { sev ->
                        FilterChip(
                            selected = state.damageSeverity == sev,
                            onClick = { onSeverityChange(sev) },
                            label = { Text(sev) }
                        )
                    }
                }
                state.fieldErrors["damage_severity"]?.let {
                    Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
                }
            }

            OutlinedTextField(
                value = state.damageRemarks,
                onValueChange = { if (it.length <= 2000) onRemarksChange(it) },
                label = { Text("Damage Remarks (Optional)") },
                placeholder = { Text("Additional observations about distress spread, depth, or affected chainage") },
                minLines = 3,
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}
