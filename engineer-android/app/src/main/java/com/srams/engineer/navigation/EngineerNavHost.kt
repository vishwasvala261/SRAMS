package com.srams.engineer.navigation

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.srams.engineer.ui.screens.dashboard.EngineerDashboardScreen
import com.srams.engineer.ui.screens.detail.InspectionDetailScreen
import com.srams.engineer.ui.screens.form.InspectionFormScreen
import com.srams.engineer.ui.screens.inspections.MyInspectionsScreen
import com.srams.engineer.ui.screens.inspections.MyScheduledInspectionsScreen
import com.srams.engineer.ui.screens.inspections.NewInspectionSelectionScreen
import com.srams.engineer.ui.screens.login.EngineerLoginScreen
import com.srams.engineer.ui.screens.notifications.EngineerNotificationsScreen
import com.srams.engineer.ui.screens.placeholder.PlaceholderScreen
import com.srams.engineer.ui.screens.profile.EngineerProfileScreen

@Composable
fun EngineerNavHost() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = EngineerRoutes.LOGIN
    ) {
        composable(EngineerRoutes.LOGIN) {
            EngineerLoginScreen(
                onLoginSuccess = {
                    navController.navigate(EngineerRoutes.DASHBOARD) {
                        popUpTo(EngineerRoutes.LOGIN) { inclusive = true }
                    }
                }
            )
        }
        composable(EngineerRoutes.DASHBOARD) {
            EngineerDashboardScreen(
                onOpenProfile = { navController.navigate(EngineerRoutes.PROFILE) },
                onOpenNewInspection = { navController.navigate(EngineerRoutes.INSPECTIONS_NEW) },
                onOpenMyInspections = { navController.navigate(EngineerRoutes.INSPECTIONS_LIST) },
                onStartAssignment = { asgnId, draftId ->
                    navController.navigate(EngineerRoutes.inspectionForm(asgnId, draftId))
                },
                onOpenNotifications = { navController.navigate(EngineerRoutes.NOTIFICATIONS) }
            )
        }
        composable(EngineerRoutes.INSPECTIONS_NEW) {
            NewInspectionSelectionScreen(
                onBack = { navController.popBackStack() },
                onViewAssigned = { navController.navigate(EngineerRoutes.INSPECTIONS_SCHEDULED) },
                onStartIndependent = { navController.navigate(EngineerRoutes.inspectionForm()) }
            )
        }
        composable(EngineerRoutes.INSPECTIONS_SCHEDULED) {
            MyScheduledInspectionsScreen(
                onBack = { navController.popBackStack() },
                onStartInspection = { asgnId, draftId ->
                    navController.navigate(EngineerRoutes.inspectionForm(asgnId, draftId))
                },
                onStartIndependent = { navController.navigate(EngineerRoutes.inspectionForm()) },
                onOpenDetail = { id -> navController.navigate(EngineerRoutes.inspectionDetail(id)) }
            )
        }
        composable(
            route = "${EngineerRoutes.INSPECTIONS_FORM}?assignmentId={assignmentId}&draftId={draftId}",
            arguments = listOf(
                navArgument("assignmentId") { type = NavType.StringType; nullable = true; defaultValue = null },
                navArgument("draftId") { type = NavType.StringType; nullable = true; defaultValue = null }
            )
        ) { backStackEntry ->
            InspectionFormScreen(
                assignmentId = backStackEntry.arguments?.getString("assignmentId"),
                draftId = backStackEntry.arguments?.getString("draftId"),
                onBack = { navController.popBackStack() }
            )
        }
        composable(EngineerRoutes.INSPECTIONS_LIST) {
            MyInspectionsScreen(
                onBack = { navController.popBackStack() },
                onNewInspection = { navController.navigate(EngineerRoutes.INSPECTIONS_NEW) },
                onStartAssignment = { asgnId, draftId ->
                    navController.navigate(EngineerRoutes.inspectionForm(asgnId, draftId))
                },
                onContinueDraft = { asgnId, draftId ->
                    navController.navigate(EngineerRoutes.inspectionForm(asgnId, draftId))
                },
                onOpenDetail = { id -> navController.navigate(EngineerRoutes.inspectionDetail(id)) }
            )
        }
        composable(
            route = EngineerRoutes.INSPECTION_DETAIL,
            arguments = listOf(navArgument("inspectionId") { type = NavType.StringType })
        ) { backStackEntry ->
            InspectionDetailScreen(
                inspectionId = backStackEntry.arguments?.getString("inspectionId").orEmpty(),
                onBack = { navController.popBackStack() }
            )
        }
        composable(EngineerRoutes.NOTIFICATIONS) {
            EngineerNotificationsScreen(
                onBack = { navController.popBackStack() },
                onOpenAssignment = { route -> navController.navigate(route) }
            )
        }
        composable(EngineerRoutes.PROFILE) {
            EngineerProfileScreen(onBack = { navController.popBackStack() })
        }
        composable(EngineerRoutes.ASSESSMENT) {
            PlaceholderScreen(moduleId = "road-assessment", onBackToHome = { navController.popBackStack() })
        }
        composable(EngineerRoutes.REPORTS) {
            PlaceholderScreen(moduleId = "inspection-reports", onBackToHome = { navController.popBackStack() })
        }
        composable(EngineerRoutes.COMPLAINTS) {
            PlaceholderScreen(moduleId = "citizen-complaints", onBackToHome = { navController.popBackStack() })
        }
        composable(EngineerRoutes.MAINTENANCE) {
            PlaceholderScreen(moduleId = "maintenance-tracking", onBackToHome = { navController.popBackStack() })
        }
    }
}
