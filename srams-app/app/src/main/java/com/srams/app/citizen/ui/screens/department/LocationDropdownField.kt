package com.srams.app.citizen.ui.screens.department

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.MenuAnchorType
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.citizen.data.repo.LocationOption

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun LocationDropdownField(
    label: String,
    placeholder: String,
    selected: LocationOption?,
    fieldState: FieldLoadState,
    onSelect: (LocationOption) -> Unit,
    onRetry: () -> Unit
) {
    var expanded by remember { mutableStateOf(false) }
    val options = (fieldState as? FieldLoadState.Content)?.options.orEmpty()
    val canOpen = fieldState is FieldLoadState.Content && options.isNotEmpty()

    val displayText = when (fieldState) {
        FieldLoadState.Loading -> "Loading..."
        FieldLoadState.Empty -> "None available"
        else -> selected?.name.orEmpty()
    }

    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        ExposedDropdownMenuBox(
            expanded = expanded && canOpen,
            onExpandedChange = { if (canOpen) expanded = !expanded }
        ) {
            OutlinedTextField(
                value = displayText,
                onValueChange = {},
                readOnly = true,
                enabled = fieldState !is FieldLoadState.Idle,
                label = { Text(label) },
                placeholder = { Text(placeholder) },
                isError = fieldState is FieldLoadState.Error,
                trailingIcon = {
                    if (fieldState is FieldLoadState.Loading) {
                        CircularProgressIndicator(
                            strokeWidth = 2.dp,
                            modifier = Modifier.size(18.dp)
                        )
                    } else {
                        ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded && canOpen)
                    }
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .menuAnchor(MenuAnchorType.PrimaryNotEditable)
            )
            ExposedDropdownMenu(
                expanded = expanded && canOpen,
                onDismissRequest = { expanded = false }
            ) {
                options.forEach { option ->
                    DropdownMenuItem(
                        text = { Text(option.name) },
                        onClick = {
                            onSelect(option)
                            expanded = false
                        }
                    )
                }
            }
        }

        if (fieldState is FieldLoadState.Error) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = fieldState.message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.error,
                    modifier = Modifier.weight(1f)
                )
                TextButton(onClick = onRetry) {
                    Text("Retry")
                }
            }
        }
    }
}
