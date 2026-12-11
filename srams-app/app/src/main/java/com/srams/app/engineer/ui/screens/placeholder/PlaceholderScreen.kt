package com.srams.app.engineer.ui.screens.placeholder

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Build
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.DirectionsCar
import androidx.compose.material.icons.outlined.ReportProblem
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

data class PlaceholderModuleMeta(
    val title: String,
    val subtitle: String,
    val emptyTitle: String,
    val emptyDesc: String,
    val icon: ImageVector
)

fun placeholderMetaFor(moduleId: String): PlaceholderModuleMeta = when (moduleId) {
    "road-assessment" -> PlaceholderModuleMeta(
        title = "Road Condition Assessment",
        subtitle = "Conduct structured road surface evaluations and field assessments.",
        emptyTitle = "No active road assessments",
        emptyDesc = "Road condition assessment workflows and field survey tools will appear here.",
        icon = Icons.Outlined.DirectionsCar
    )
    "inspection-reports" -> PlaceholderModuleMeta(
        title = "Inspection Reports",
        subtitle = "Review submitted field inspection reports and verification records.",
        emptyTitle = "No inspection reports available",
        emptyDesc = "Completed inspection reports submitted under your account will be listed here.",
        icon = Icons.Outlined.Description
    )
    "citizen-complaints" -> PlaceholderModuleMeta(
        title = "Citizen Complaints Around Me",
        subtitle = "Discover citizen-reported road issues within your operational area.",
        emptyTitle = "No citizen complaints available",
        emptyDesc = "Citizen-reported road issues relevant to your surrounding area will appear here once submitted.",
        icon = Icons.Outlined.ReportProblem
    )
    else -> PlaceholderModuleMeta(
        title = "Maintenance Tracking",
        subtitle = "Monitor assigned road repair tasks and maintenance progress.",
        emptyTitle = "No maintenance tasks assigned",
        emptyDesc = "Road maintenance works assigned to your department will be tracked in this workspace.",
        icon = Icons.Outlined.Build
    )
}

// Website source: src/pages/engineer/EngineerModulePlaceholder.jsx
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PlaceholderScreen(
    moduleId: String,
    onBackToHome: () -> Unit
) {
    val meta = placeholderMetaFor(moduleId)
    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text(meta.title) },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    titleContentColor = MaterialTheme.colorScheme.onPrimary
                )
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = MaterialTheme.shapes.large,
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Box(
                        modifier = Modifier
                            .size(56.dp)
                            .background(
                                MaterialTheme.colorScheme.primaryContainer,
                                CircleShape
                            ),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = meta.icon,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(28.dp)
                        )
                    }
                    Spacer(Modifier.height(16.dp))
                    Text(
                        text = meta.emptyTitle,
                        style = MaterialTheme.typography.titleLarge,
                        textAlign = TextAlign.Center
                    )
                    Spacer(Modifier.height(8.dp))
                    Text(
                        text = meta.emptyDesc,
                        style = MaterialTheme.typography.bodyMedium,
                        textAlign = TextAlign.Center
                    )
                    Spacer(Modifier.height(20.dp))
                    Button(
                        onClick = onBackToHome,
                        modifier = Modifier.height(48.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.primary,
                            contentColor = MaterialTheme.colorScheme.onPrimary
                        )
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp)
                        )
                        Spacer(Modifier.size(8.dp))
                        Text(
                            text = "Back to Home",
                            color = MaterialTheme.colorScheme.onPrimary
                        )
                    }
                }
            }
        }
    }
}
