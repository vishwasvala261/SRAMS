package com.srams.app.citizen.ui.screens.complaints

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.srams.app.citizen.data.mock.SampleData
import com.srams.app.citizen.navigation.Routes
import com.srams.app.citizen.ui.components.EmptyState
import com.srams.app.citizen.ui.components.ErrorState
import com.srams.app.citizen.ui.components.LoadingState
import com.srams.app.citizen.ui.components.ReportCard
import com.srams.app.citizen.ui.components.ScreenDebugState
import com.srams.app.citizen.ui.components.SramsBottomBar
import kotlinx.coroutines.delay

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ComplaintsScreen(
    onComplaintClick: (String) -> Unit,
    onStartReport: () -> Unit,
    onBottomNavigate: (String) -> Unit,
    initialState: ScreenDebugState = ScreenDebugState.CONTENT
) {
    var uiState by rememberSaveable { mutableStateOf(initialState) }
    var isRefreshing by rememberSaveable { mutableStateOf(false) }

    LaunchedEffect(isRefreshing) {
        if (isRefreshing) {
            delay(500)
            isRefreshing = false
        }
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("My Complaints") },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background
                )
            )
        },
        bottomBar = { SramsBottomBar(currentRoute = Routes.COMPLAINTS, onNavigate = onBottomNavigate) }
    ) { innerPadding ->
        PullToRefreshBox(
            isRefreshing = isRefreshing,
            onRefresh = { isRefreshing = true },
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(20.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                when (uiState) {
                    ScreenDebugState.LOADING -> item { LoadingState("Loading your complaints...") }
                    ScreenDebugState.ERROR -> item {
                        ErrorState(onRetry = { uiState = ScreenDebugState.CONTENT })
                    }
                    ScreenDebugState.EMPTY -> item {
                        EmptyState(
                            title = "No complaints submitted",
                            message = "You have not submitted any road reports yet. Pull down to refresh or start a new report.",
                            actionLabel = "Report a Road Problem",
                            onAction = onStartReport
                        )
                    }
                    ScreenDebugState.CONTENT -> {
                        if (SampleData.complaints.isEmpty()) {
                            item {
                                Box {
                                    EmptyState(
                                        title = "No complaints submitted",
                                        message = "Start a new report to track repairs here.",
                                        actionLabel = "Report a Road Problem",
                                        onAction = onStartReport
                                    )
                                }
                            }
                        } else {
                            items(SampleData.complaints, key = { it.id }) { complaint ->
                                ReportCard(
                                    complaint = complaint,
                                    onClick = { onComplaintClick(complaint.id) }
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
