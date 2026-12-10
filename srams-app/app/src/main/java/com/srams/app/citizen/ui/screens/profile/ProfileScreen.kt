package com.srams.app.citizen.ui.screens.profile

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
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
import com.srams.app.citizen.ui.components.PrimaryButton
import com.srams.app.citizen.ui.components.ScreenDebugState
import com.srams.app.citizen.ui.components.SramsBottomBar

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProfileScreen(
    onLogout: () -> Unit,
    onBottomNavigate: (String) -> Unit,
    initialState: ScreenDebugState = ScreenDebugState.CONTENT
) {
    var uiState by rememberSaveable { mutableStateOf(initialState) }
    var isEditing by rememberSaveable { mutableStateOf(false) }
    var name by rememberSaveable { mutableStateOf(SampleData.citizenProfile.name) }
    var email by rememberSaveable { mutableStateOf(SampleData.citizenProfile.email) }
    var phone by rememberSaveable { mutableStateOf(SampleData.citizenProfile.phone) }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Profile") },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background
                )
            )
        },
        bottomBar = { SramsBottomBar(currentRoute = Routes.PROFILE, onNavigate = onBottomNavigate) }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(20.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            when (uiState) {
                ScreenDebugState.LOADING -> LoadingState("Loading profile...")
                ScreenDebugState.ERROR -> ErrorState(onRetry = { uiState = ScreenDebugState.CONTENT })
                ScreenDebugState.EMPTY -> EmptyState(
                    title = "No profile loaded",
                    message = "Sign in again to view your citizen details."
                )
                ScreenDebugState.CONTENT -> {
                    Card(
                        shape = MaterialTheme.shapes.large,
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
                    ) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp)
                        ) {
                            Text("Citizen details", style = MaterialTheme.typography.titleLarge)
                            if (isEditing) {
                                OutlinedTextField(
                                    value = name,
                                    onValueChange = { name = it },
                                    label = { Text("Full name") },
                                    modifier = Modifier.fillMaxWidth()
                                )
                                OutlinedTextField(
                                    value = email,
                                    onValueChange = { email = it },
                                    label = { Text("Email") },
                                    modifier = Modifier.fillMaxWidth()
                                )
                                OutlinedTextField(
                                    value = phone,
                                    onValueChange = { phone = it },
                                    label = { Text("Phone number") },
                                    modifier = Modifier.fillMaxWidth()
                                )
                            } else {
                                ProfileItem("Name", name)
                                ProfileItem("Email", email)
                                ProfileItem("Phone", phone)
                            }
                        }
                    }

                    PrimaryButton(
                        text = if (isEditing) "Save changes" else "Edit profile",
                        onClick = { isEditing = !isEditing }
                    )

                    Spacer(modifier = Modifier.height(4.dp))

                    OutlinedButton(
                        onClick = onLogout,
                        shape = MaterialTheme.shapes.medium,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 52.dp)
                    ) {
                        Text("Log out", color = MaterialTheme.colorScheme.error)
                    }
                }
            }
        }
    }
}

@Composable
private fun ProfileItem(label: String, value: String) {
    Column {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(text = value, style = MaterialTheme.typography.bodyLarge)
    }
}
