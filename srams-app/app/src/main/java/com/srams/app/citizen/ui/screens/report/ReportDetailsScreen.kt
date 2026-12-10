package com.srams.app.citizen.ui.screens.report

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.srams.app.citizen.data.mock.ProblemDuration
import com.srams.app.citizen.data.mock.ProblemType
import com.srams.app.citizen.ui.components.PrimaryButton
import com.srams.app.citizen.util.Validators

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun ReportDetailsScreen(
    viewModel: ReportFormViewModel,
    onBack: () -> Unit,
    onNext: () -> Unit
) {
    val draft by viewModel.draft.collectAsStateWithLifecycle()
    val isNextEnabled = Validators.isDetailsValid(
        draft.problemType,
        draft.problemDuration,
        draft.description
    )

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Step 2 of 4: Details") },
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
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text("Problem type *", style = MaterialTheme.typography.titleMedium)
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                ProblemType.entries.forEach { type ->
                    FilterChip(
                        selected = draft.problemType == type,
                        onClick = { viewModel.onProblemTypeSelected(type) },
                        label = { Text(type.label) }
                    )
                }
            }

            Text("How long has this existed? *", style = MaterialTheme.typography.titleMedium)
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                ProblemDuration.entries.forEach { duration ->
                    FilterChip(
                        selected = draft.problemDuration == duration,
                        onClick = { viewModel.onDurationSelected(duration) },
                        label = { Text(duration.label) }
                    )
                }
            }

            OutlinedTextField(
                value = draft.description,
                onValueChange = { next ->
                    if (next.length <= Validators.MAX_DESCRIPTION_LENGTH) {
                        viewModel.onDescriptionChanged(next)
                    }
                },
                label = { Text("Additional description (optional)") },
                supportingText = {
                    Text("${draft.description.length} / ${Validators.MAX_DESCRIPTION_LENGTH}")
                },
                minLines = 3,
                maxLines = 5,
                modifier = Modifier.fillMaxWidth()
            )

            Spacer(modifier = Modifier.height(8.dp))

            PrimaryButton(
                text = "Continue to location",
                enabled = isNextEnabled,
                onClick = onNext
            )
        }
    }
}
