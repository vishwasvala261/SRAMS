package com.srams.app.citizen.ui.components

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.shared.ui.components.EmptyState as SharedEmptyState
import com.srams.shared.ui.components.ErrorState as SharedErrorState
import com.srams.shared.ui.components.LoadingState as SharedLoadingState

enum class ScreenDebugState(val label: String) {
    CONTENT("Content"),
    LOADING("Loading"),
    EMPTY("Empty"),
    ERROR("Error")
}

@Composable
fun DebugStateBar(
    selected: ScreenDebugState,
    onSelect: (ScreenDebugState) -> Unit,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        ScreenDebugState.entries.forEach { state ->
            FilterChip(
                selected = selected == state,
                onClick = { onSelect(state) },
                label = { Text(state.label) }
            )
        }
    }
}

@Composable
fun LoadingState(
    message: String = "Loading information...",
    modifier: Modifier = Modifier
) {
    SharedLoadingState(loadingText = message, modifier = modifier)
}

@Composable
fun EmptyState(
    title: String,
    message: String,
    actionLabel: String? = null,
    onAction: (() -> Unit)? = null,
    modifier: Modifier = Modifier
) {
    SharedEmptyState(
        title = title,
        message = message,
        actionLabel = actionLabel,
        onAction = onAction,
        modifier = modifier
    )
}

@Composable
fun ErrorState(
    title: String = "Something went wrong",
    message: String = "We could not load this screen right now. Please try again.",
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    SharedErrorState(
        message = message,
        retryLabel = "Try again",
        onRetry = onRetry,
        title = title,
        modifier = modifier
    )
}
