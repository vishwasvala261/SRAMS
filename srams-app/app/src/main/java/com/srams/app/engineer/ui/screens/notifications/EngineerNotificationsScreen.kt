package com.srams.app.engineer.ui.screens.notifications

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.srams.app.engineer.data.mock.EngineerNotification
import com.srams.app.engineer.data.mock.UiState
import com.srams.app.engineer.ui.components.EmptyStateView
import com.srams.app.engineer.ui.components.ErrorStateView
import com.srams.app.engineer.ui.components.LoadingStateView
import com.srams.app.engineer.ui.components.StatusPill

// Website source: src/pages/engineer/EngineerNotifications.jsx lines 81-185
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EngineerNotificationsScreen(
    onBack: () -> Unit,
    onOpenAssignment: (String) -> Unit,
    viewModel: EngineerNotificationsViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Notifications") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    titleContentColor = MaterialTheme.colorScheme.onPrimary,
                    navigationIconContentColor = MaterialTheme.colorScheme.onPrimary
                )
            )
        }
    ) { padding ->
        when (val state = uiState) {
            is UiState.Loading -> LoadingStateView(loadingText = "Loading notifications...", modifier = Modifier.padding(padding))
            is UiState.Empty -> Column(Modifier.padding(padding).padding(16.dp)) {
                EmptyStateView(state.title, state.message)
            }
            is UiState.Error -> Column(Modifier.padding(padding).padding(16.dp)) {
                ErrorStateView(state.message.ifBlank { "Unable to load notifications right now." }, onRetry = viewModel::loadNotifications)
            }
            is UiState.Success -> {
                val data = state.data
                val heading = if (data.unreadCount > 0) "Notifications (${data.unreadCount} Unread)" else "Notifications"
                LazyColumn(
                    modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    item {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("Department inspection assignments, deadline updates, and reassignment alerts.", style = MaterialTheme.typography.bodyMedium)
                            Text(heading, style = MaterialTheme.typography.titleLarge)
                            Text("Stay informed about newly scheduled inspections and assignment updates.", style = MaterialTheme.typography.bodyMedium)
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = viewModel::loadNotifications, modifier = Modifier.height(48.dp)) {
                                    Text("Refresh")
                                }
                                Button(
                                    onClick = viewModel::markAllRead,
                                    enabled = !data.markingAll && data.unreadCount > 0,
                                    modifier = Modifier.weight(1f).height(48.dp),
                                    colors = ButtonDefaults.buttonColors(
                                        containerColor = MaterialTheme.colorScheme.primary,
                                        contentColor = MaterialTheme.colorScheme.onPrimary
                                    )
                                ) {
                                    Text(if (data.markingAll) "Updating..." else "Mark All as Read", color = MaterialTheme.colorScheme.onPrimary)
                                }
                            }
                        }
                    }
                    items(data.notifications, key = { it.notificationId }) { note ->
                        NotificationItemCard(note, {
                            if (note.unread) viewModel.markRead(note.notificationId)
                            note.actionUrl?.let(onOpenAssignment)
                        }, { viewModel.markRead(note.notificationId) })
                    }
                }
            }
        }
    }
}

@Composable
private fun NotificationItemCard(
    note: EngineerNotification,
    onOpen: () -> Unit,
    onMarkRead: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                if (note.unread) StatusPill("Unread")
                Text(note.timestamp, style = MaterialTheme.typography.labelSmall)
            }
            Text(note.title, style = MaterialTheme.typography.titleMedium)
            Text(note.message, style = MaterialTheme.typography.bodyMedium)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (!note.actionUrl.isNullOrBlank()) {
                    Button(
                        onClick = onOpen,
                        modifier = Modifier.height(48.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.primary,
                            contentColor = MaterialTheme.colorScheme.onPrimary
                        )
                    ) { Text("Open Assignment", color = MaterialTheme.colorScheme.onPrimary) }
                }
                if (note.unread) {
                    OutlinedButton(onClick = onMarkRead, modifier = Modifier.height(48.dp)) {
                        Text("Mark Read")
                    }
                }
            }
        }
    }
}
