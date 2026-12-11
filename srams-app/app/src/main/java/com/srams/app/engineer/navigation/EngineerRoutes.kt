package com.srams.app.engineer.navigation

object EngineerRoutes {
    const val LOGIN = "engineer/login"
    const val DASHBOARD = "engineer/dashboard"
    const val INSPECTIONS_NEW = "engineer/inspections/new"
    const val INSPECTIONS_SCHEDULED = "engineer/inspections/scheduled"
    const val INSPECTIONS_FORM = "engineer/inspections/form"
    const val INSPECTIONS_LIST = "engineer/inspections"
    const val INSPECTION_DETAIL = "engineer/inspections/{inspectionId}"
    const val ASSESSMENT = "engineer/assessment"
    const val REPORTS = "engineer/reports"
    const val COMPLAINTS = "engineer/complaints"
    const val MAINTENANCE = "engineer/maintenance"
    const val NOTIFICATIONS = "engineer/notifications"
    const val PROFILE = "engineer/profile"

    fun inspectionForm(assignmentId: String? = null, draftId: String? = null): String {
        val params = buildList {
            if (!assignmentId.isNullOrBlank()) add("assignmentId=$assignmentId")
            if (!draftId.isNullOrBlank()) add("draftId=$draftId")
        }
        return if (params.isEmpty()) INSPECTIONS_FORM else "$INSPECTIONS_FORM?${params.joinToString("&")}"
    }

    fun inspectionDetail(inspectionId: String): String = "engineer/inspections/$inspectionId"
}
