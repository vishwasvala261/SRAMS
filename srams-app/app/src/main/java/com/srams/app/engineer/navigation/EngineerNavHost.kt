package com.srams.app.engineer.navigation

import androidx.compose.runtime.Composable
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.composable
import androidx.navigation.navArgument
import androidx.navigation.navigation
import com.srams.app.engineer.ui.screens.dashboard.EngineerDashboardScreen
import com.srams.app.engineer.ui.screens.detail.InspectionDetailScreen
import com.srams.app.engineer.ui.screens.form.InspectionFormScreen
import com.srams.app.engineer.ui.screens.inspections.MyInspectionsScreen
import com.srams.app.engineer.ui.screens.inspections.MyScheduledInspectionsScreen
import com.srams.app.engineer.ui.screens.inspections.NewInspectionSelectionScreen
import com.srams.app.engineer.ui.screens.login.EngineerLoginScreen
import com.srams.app.engineer.ui.screens.notifications.EngineerNotificationsScreen
import com.srams.app.engineer.ui.screens.placeholder.PlaceholderScreen
import com.srams.app.engineer.ui.screens.profile.EngineerProfileScreen
import com.srams.shared.ui.theme.SramsTheme

private fun NavGraphBuilder.engineerRoute(
    route: String,
    content: @Composable () -> Unit
) {
    composable(route) { SramsTheme { content() } }
}

fun NavGraphBuilder.engineerNavGraph(navController: NavHostController) {
    navigation(startDestination = EngineerRoutes.LOGIN, route = "engineer/start") {
        engineerRoute(EngineerRoutes.LOGIN) {
            EngineerLoginScreen(
                onLoginSuccess = {
                    navController.navigate(EngineerRoutes.DASHBOARD) {
                        popUpTo(EngineerRoutes.LOGIN) { inclusive = true }
                    }
                }
            )
        }
        engineerRoute(EngineerRoutes.DASHBOARD) {
            EngineerDashboardScreen(
                onUnauthorized = {
                    navController.navigate(EngineerRoutes.LOGIN) {
                        popUpTo(EngineerRoutes.DASHBOARD) { inclusive = true }
                    }
                },
                onOpenProfile = { navController.navigate(EngineerRoutes.PROFILE) },
                onOpenNewInspection = { navController.navigate(EngineerRoutes.INSPECTIONS_NEW) },
                onOpenMyInspections = { navController.navigate(EngineerRoutes.INSPECTIONS_LIST) },
                onStartAssignment = { asgnId, draftId ->
                    navController.navigate(EngineerRoutes.inspectionForm(asgnId, draftId))
                },
                onOpenNotifications = { navController.navigate(EngineerRoutes.NOTIFICATIONS) }
            )
        }
        engineerRoute(EngineerRoutes.INSPECTIONS_NEW) {
            NewInspectionSelectionScreen(
                onBack = { navController.popBackStack() },
                onViewAssigned = { navController.navigate(EngineerRoutes.INSPECTIONS_SCHEDULED) },
                onStartIndependent = { navController.navigate(EngineerRoutes.inspectionForm()) }
            )
        }
        engineerRoute(EngineerRoutes.INSPECTIONS_SCHEDULED) {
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
            SramsTheme {
                InspectionFormScreen(
                    assignmentId = backStackEntry.arguments?.getString("assignmentId"),
                    draftId = backStackEntry.arguments?.getString("draftId"),
                    onBack = { navController.popBackStack() },
                    onUnauthorized = {
                        navController.navigate(EngineerRoutes.LOGIN) {
                            popUpTo(EngineerRoutes.DASHBOARD) { inclusive = true }
                        }
                    }
                )
            }
        }
        engineerRoute(EngineerRoutes.INSPECTIONS_LIST) {
            MyInspectionsScreen(
                onBack = { navController.popBackStack() },
                onUnauthorized = {
                    navController.navigate(EngineerRoutes.LOGIN) {
                        popUpTo(EngineerRoutes.DASHBOARD) { inclusive = true }
                    }
                },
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
            SramsTheme {
                InspectionDetailScreen(
                    inspectionId = backStackEntry.arguments?.getString("inspectionId").orEmpty(),
                    onBack = { navController.popBackStack() }
                )
            }
        }
        engineerRoute(EngineerRoutes.NOTIFICATIONS) {
            EngineerNotificationsScreen(
                onBack = { navController.popBackStack() },
                onOpenAssignment = { route -> navController.navigate(route) }
            )
        }
        engineerRoute(EngineerRoutes.PROFILE) {
            EngineerProfileScreen(
                onBack = { navController.popBackStack() },
                onUnauthorized = {
                    navController.navigate(EngineerRoutes.LOGIN) {
                        popUpTo(EngineerRoutes.DASHBOARD) { inclusive = true }
                    }
                }
            )
        }
        engineerRoute(EngineerRoutes.ASSESSMENT) {
            PlaceholderScreen(moduleId = "road-assessment", onBackToHome = { navController.popBackStack() })
        }
        engineerRoute(EngineerRoutes.REPORTS) {
            PlaceholderScreen(moduleId = "inspection-reports", onBackToHome = { navController.popBackStack() })
        }
        engineerRoute(EngineerRoutes.COMPLAINTS) {
            PlaceholderScreen(moduleId = "citizen-complaints", onBackToHome = { navController.popBackStack() })
        }
        engineerRoute(EngineerRoutes.MAINTENANCE) {
            PlaceholderScreen(moduleId = "maintenance-tracking", onBackToHome = { navController.popBackStack() })
        }
    }
}
