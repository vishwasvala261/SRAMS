package com.srams.app.citizen.navigation

import androidx.compose.runtime.Composable
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.composable
import androidx.navigation.navArgument
import androidx.navigation.navigation
import com.srams.app.citizen.data.mock.SampleData
import com.srams.app.citizen.ui.screens.auth.LoginScreen
import com.srams.app.citizen.ui.screens.auth.RegisterScreen
import com.srams.app.citizen.ui.screens.complaints.ComplaintDetailScreen
import com.srams.app.citizen.ui.screens.complaints.ComplaintsScreen
import com.srams.app.citizen.ui.screens.department.DepartmentSelectionScreen
import com.srams.app.citizen.ui.screens.home.HomeScreen
import com.srams.app.citizen.ui.screens.profile.ProfileScreen
import com.srams.app.citizen.ui.screens.report.ReportDetailsScreen
import com.srams.app.citizen.ui.screens.report.ReportDraftState
import com.srams.app.citizen.ui.screens.report.ReportFormViewModel
import com.srams.app.citizen.ui.screens.report.ReportLocationScreen
import com.srams.app.citizen.ui.screens.report.ReportPhotosScreen
import com.srams.app.citizen.ui.screens.report.ReportReviewScreen
import com.srams.app.citizen.ui.screens.success.ReportSuccessScreen
import com.srams.app.citizen.ui.screens.welcome.WelcomeScreen
import com.srams.shared.ui.theme.CitizenTheme

object Routes {
    const val WELCOME = "welcome"
    const val LOGIN = "login"
    const val REGISTER = "register"
    const val HOME = "home"
    const val DEPARTMENT = "department"
    const val REPORT_PHOTOS = "report/photos"
    const val REPORT_DETAILS = "report/details"
    const val REPORT_LOCATION = "report/location"
    const val REPORT_REVIEW = "report/review"
    const val REPORT_SUCCESS = "report/success"
    const val COMPLAINTS = "complaints"
    const val COMPLAINT_DETAIL = "complaint/{id}"
    const val PROFILE = "profile"

    fun complaintDetail(id: String): String = "complaint/$id"
}

private fun NavGraphBuilder.citizenRoute(
    route: String,
    content: @Composable () -> Unit
) {
    composable(route) { CitizenTheme { content() } }
}

fun NavGraphBuilder.citizenNavGraph(
    navController: NavHostController,
    reportDraft: ReportDraftState,
    formViewModel: ReportFormViewModel
) {
    val navigateToTab: (String) -> Unit = { route ->
        navController.navigate(route) {
            popUpTo(Routes.HOME) { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }
    val enterToHome: () -> Unit = {
        navController.navigate(Routes.HOME) {
            popUpTo(Routes.WELCOME) { inclusive = true }
        }
    }

    navigation(startDestination = Routes.WELCOME, route = "citizen/start") {
        citizenRoute(Routes.WELCOME) {
            WelcomeScreen(
                onLoginClick = { navController.navigate(Routes.LOGIN) },
                onRegisterClick = { navController.navigate(Routes.REGISTER) }
            )
        }
        citizenRoute(Routes.LOGIN) {
            LoginScreen(
                onBack = { navController.popBackStack() },
                onLoginValid = enterToHome,
                onGoToRegister = { navController.navigate(Routes.REGISTER) }
            )
        }
        citizenRoute(Routes.REGISTER) {
            RegisterScreen(
                onBack = { navController.popBackStack() },
                onRegisterValid = enterToHome,
                onGoToLogin = { navController.navigate(Routes.LOGIN) }
            )
        }
        citizenRoute(Routes.HOME) {
            HomeScreen(
                onStartReport = { navController.navigate(Routes.DEPARTMENT) },
                onComplaintClick = { id -> navController.navigate(Routes.complaintDetail(id)) },
                onBottomNavigate = navigateToTab
            )
        }
        citizenRoute(Routes.DEPARTMENT) {
            DepartmentSelectionScreen(
                selectedDepartment = reportDraft.departmentName,
                onConfirmDepartment = { dept ->
                    reportDraft.departmentName = dept
                    navController.navigate(Routes.REPORT_PHOTOS)
                },
                onBack = { navController.popBackStack() }
            )
        }
        citizenRoute(Routes.REPORT_PHOTOS) {
            ReportPhotosScreen(
                draft = reportDraft,
                onBack = { navController.popBackStack() },
                onNext = { navController.navigate(Routes.REPORT_DETAILS) }
            )
        }
        citizenRoute(Routes.REPORT_DETAILS) {
            ReportDetailsScreen(
                viewModel = formViewModel,
                onBack = { navController.popBackStack() },
                onNext = { navController.navigate(Routes.REPORT_LOCATION) }
            )
        }
        citizenRoute(Routes.REPORT_LOCATION) {
            ReportLocationScreen(
                viewModel = formViewModel,
                onBack = { navController.popBackStack() },
                onNext = { navController.navigate(Routes.REPORT_REVIEW) }
            )
        }
        citizenRoute(Routes.REPORT_REVIEW) {
            ReportReviewScreen(
                viewModel = formViewModel,
                onBack = { navController.popBackStack() },
                onEditDepartment = { navController.popBackStack(Routes.DEPARTMENT, false) },
                onEditPhotos = { navController.popBackStack(Routes.REPORT_PHOTOS, false) },
                onEditDetails = { navController.popBackStack(Routes.REPORT_DETAILS, false) },
                onEditLocation = { navController.popBackStack(Routes.REPORT_LOCATION, false) }
            )
        }
        citizenRoute(Routes.REPORT_SUCCESS) {
            ReportSuccessScreen(
                onViewComplaint = {
                    val sampleId = SampleData.complaints.first().id
                    navController.navigate(Routes.complaintDetail(sampleId))
                },
                onBackToHome = { navController.popBackStack(Routes.HOME, inclusive = false) }
            )
        }
        citizenRoute(Routes.COMPLAINTS) {
            ComplaintsScreen(
                onComplaintClick = { id -> navController.navigate(Routes.complaintDetail(id)) },
                onStartReport = { navController.navigate(Routes.DEPARTMENT) },
                onBottomNavigate = navigateToTab
            )
        }
        composable(
            route = Routes.COMPLAINT_DETAIL,
            arguments = listOf(navArgument("id") { type = NavType.StringType })
        ) { backStackEntry ->
            val id = backStackEntry.arguments?.getString("id").orEmpty()
            CitizenTheme {
                ComplaintDetailScreen(complaintId = id, onBack = { navController.popBackStack() })
            }
        }
        citizenRoute(Routes.PROFILE) {
            ProfileScreen(
                onLogout = {
                    navController.navigate(Routes.WELCOME) {
                        popUpTo(Routes.HOME) { inclusive = true }
                    }
                },
                onBottomNavigate = navigateToTab
            )
        }
    }
}
