package com.srams.citizen.navigation

import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.srams.citizen.data.mock.SampleData
import com.srams.citizen.di.AppContainer
import com.srams.citizen.ui.screens.auth.LoginScreen
import com.srams.citizen.ui.screens.auth.RegisterScreen
import com.srams.citizen.ui.screens.complaints.ComplaintDetailScreen
import com.srams.citizen.ui.screens.complaints.ComplaintsScreen
import com.srams.citizen.ui.screens.department.DepartmentSelectionScreen
import com.srams.citizen.ui.screens.home.HomeScreen
import com.srams.citizen.ui.screens.profile.ProfileScreen
import com.srams.citizen.ui.screens.report.ReportDetailsScreen
import com.srams.citizen.ui.screens.report.ReportDraftState
import com.srams.citizen.ui.screens.report.ReportFormViewModel
import com.srams.citizen.ui.screens.report.ReportLocationScreen
import com.srams.citizen.ui.screens.report.ReportPhotosScreen
import com.srams.citizen.ui.screens.report.ReportReviewScreen
import com.srams.citizen.ui.screens.success.ReportSuccessScreen
import com.srams.citizen.ui.screens.welcome.WelcomeScreen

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

@Composable
fun SramsNavGraph(
    navController: NavHostController = rememberNavController()
) {
    val reportDraft = remember { ReportDraftState() }
    val formViewModel: ReportFormViewModel = viewModel(
        factory = AppContainer.reportFormViewModelFactory(LocalContext.current)
    )
    val navigateToTab: (String) -> Unit = { route ->
        navController.navigate(route) {
            popUpTo(Routes.HOME) { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }
    val enterToHome: () -> Unit = {
        navController.navigate(Routes.HOME) {
            popUpTo(navController.graph.findStartDestination().id) { inclusive = true }
        }
    }

    NavHost(
        navController = navController,
        startDestination = Routes.WELCOME,
        enterTransition = { fadeIn(tween(240)) },
        exitTransition = { fadeOut(tween(240)) }
    ) {
        composable(Routes.WELCOME) {
            WelcomeScreen(
                onLoginClick = { navController.navigate(Routes.LOGIN) },
                onRegisterClick = { navController.navigate(Routes.REGISTER) }
            )
        }
        composable(Routes.LOGIN) {
            LoginScreen(
                onBack = { navController.popBackStack() },
                onLoginValid = enterToHome,
                onGoToRegister = { navController.navigate(Routes.REGISTER) }
            )
        }
        composable(Routes.REGISTER) {
            RegisterScreen(
                onBack = { navController.popBackStack() },
                onRegisterValid = enterToHome,
                onGoToLogin = { navController.navigate(Routes.LOGIN) }
            )
        }
        composable(Routes.HOME) {
            HomeScreen(
                onStartReport = { navController.navigate(Routes.DEPARTMENT) },
                onComplaintClick = { id -> navController.navigate(Routes.complaintDetail(id)) },
                onBottomNavigate = navigateToTab
            )
        }
        composable(Routes.DEPARTMENT) {
            DepartmentSelectionScreen(
                selectedDepartment = reportDraft.departmentName,
                onConfirmDepartment = { dept ->
                    reportDraft.departmentName = dept
                    navController.navigate(Routes.REPORT_PHOTOS)
                },
                onBack = { navController.popBackStack() }
            )
        }
        composable(Routes.REPORT_PHOTOS) {
            ReportPhotosScreen(
                draft = reportDraft,
                onBack = { navController.popBackStack() },
                onNext = { navController.navigate(Routes.REPORT_DETAILS) }
            )
        }
        composable(Routes.REPORT_DETAILS) {
            ReportDetailsScreen(
                viewModel = formViewModel,
                onBack = { navController.popBackStack() },
                onNext = { navController.navigate(Routes.REPORT_LOCATION) }
            )
        }
        composable(Routes.REPORT_LOCATION) {
            ReportLocationScreen(
                viewModel = formViewModel,
                onBack = { navController.popBackStack() },
                onNext = { navController.navigate(Routes.REPORT_REVIEW) }
            )
        }
        composable(Routes.REPORT_REVIEW) {
            ReportReviewScreen(
                viewModel = formViewModel,
                onBack = { navController.popBackStack() },
                onEditDepartment = { navController.popBackStack(Routes.DEPARTMENT, false) },
                onEditPhotos = { navController.popBackStack(Routes.REPORT_PHOTOS, false) },
                onEditDetails = { navController.popBackStack(Routes.REPORT_DETAILS, false) },
                onEditLocation = { navController.popBackStack(Routes.REPORT_LOCATION, false) }
            )
        }
        composable(Routes.REPORT_SUCCESS) {
            ReportSuccessScreen(
                onViewComplaint = {
                    val sampleId = SampleData.complaints.first().id
                    navController.navigate(Routes.complaintDetail(sampleId))
                },
                onBackToHome = {
                    navController.popBackStack(Routes.HOME, inclusive = false)
                }
            )
        }
        composable(Routes.COMPLAINTS) {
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
            ComplaintDetailScreen(
                complaintId = id,
                onBack = { navController.popBackStack() }
            )
        }
        composable(Routes.PROFILE) {
            ProfileScreen(
                onLogout = {
                    navController.navigate(Routes.WELCOME) {
                        popUpTo(navController.graph.findStartDestination().id) { inclusive = true }
                    }
                },
                onBottomNavigate = navigateToTab
            )
        }
    }
}
