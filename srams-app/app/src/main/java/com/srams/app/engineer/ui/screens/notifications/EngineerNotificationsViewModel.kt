package com.srams.app.engineer.ui.screens.notifications

import androidx.lifecycle.ViewModel
import com.srams.app.engineer.data.mock.EngineerNotification
import com.srams.app.engineer.data.mock.MockEngineerData
import com.srams.app.engineer.data.mock.UiState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class NotificationsData(
    val notifications: List<EngineerNotification>,
    val unreadCount: Int,
    val markingAll: Boolean = false
)

class EngineerNotificationsViewModel : ViewModel() {
    private val _uiState = MutableStateFlow<UiState<NotificationsData>>(UiState.Loading)
    val uiState: StateFlow<UiState<NotificationsData>> = _uiState.asStateFlow()

    init {
        loadNotifications()
    }

    fun loadNotifications() {
        val items = MockEngineerData.notifications
        if (items.isEmpty()) {
            // Website source: src/pages/engineer/EngineerNotifications.jsx lines 133-135
            _uiState.value = UiState.Empty(
                title = "No notifications available",
                message = "Inspection assignments, deadline changes, and reassignment alerts will appear here."
            )
        } else {
            _uiState.value = UiState.Success(
                NotificationsData(
                    notifications = items,
                    unreadCount = items.count { it.unread }
                )
            )
        }
    }

    fun markRead(notificationId: String) {
        _uiState.update { state ->
            if (state !is UiState.Success) return@update state
            val updated = state.data.notifications.map {
                if (it.notificationId == notificationId) it.copy(unread = false) else it
            }
            state.copy(
                data = state.data.copy(
                    notifications = updated,
                    unreadCount = updated.count { it.unread }
                )
            )
        }
    }

    fun markAllRead() {
        _uiState.update { state ->
            if (state !is UiState.Success || state.data.unreadCount == 0) return@update state
            val updated = state.data.notifications.map { it.copy(unread = false) }
            state.copy(
                data = state.data.copy(
                    notifications = updated,
                    unreadCount = 0,
                    markingAll = false
                )
            )
        }
    }
}
