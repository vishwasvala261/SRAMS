package com.srams.app.navigation

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.srams.app.citizen.di.AppContainer
import com.srams.app.citizen.navigation.citizenNavGraph
import com.srams.app.citizen.ui.screens.report.ReportDraftState
import com.srams.app.citizen.ui.screens.report.ReportFormViewModel
import com.srams.app.engineer.navigation.engineerNavGraph
import com.srams.app.ui.welcome.WelcomeScreen

object AppRoutes {
    const val WELCOME = "app/welcome"
    const val CITIZEN_START = "citizen/start"
    const val ENGINEER_START = "engineer/start"
}

@Composable
fun AppNavHost() {
    val navController = rememberNavController()
    val reportDraft = remember { ReportDraftState() }
    val formViewModel: ReportFormViewModel = viewModel(
        factory = AppContainer.reportFormViewModelFactory(LocalContext.current)
    )

    NavHost(
        navController = navController,
        startDestination = AppRoutes.WELCOME
    ) {
        composable(AppRoutes.WELCOME) {
            WelcomeScreen(
                onCitizenClick = { navController.navigate(AppRoutes.CITIZEN_START) },
                onEngineerClick = { navController.navigate(AppRoutes.ENGINEER_START) }
            )
        }
        citizenNavGraph(
            navController = navController,
            reportDraft = reportDraft,
            formViewModel = formViewModel
        )
        engineerNavGraph(navController = navController)
    }
}
