package com.srams.app.citizen.data.mock

/**
 * Exact enum values and display labels from AGENTS.md Section 8.
 */
enum class ProblemType(val code: String, val label: String) {
    POTHOLE("POTHOLE", "Pothole"),
    ROAD_CRACK("ROAD_CRACK", "Road crack"),
    UNEVEN_SURFACE("UNEVEN_SURFACE", "Uneven road surface"),
    WATERLOGGING("WATERLOGGING", "Waterlogging"),
    SUBSIDENCE("SUBSIDENCE", "Road subsidence or sinking"),
    OTHER("OTHER", "Other"),
    NOT_SURE("NOT_SURE", "Not sure")
}

enum class ProblemDuration(val code: String, val label: String) {
    LESS_THAN_1_DAY("LESS_THAN_1_DAY", "Less than 1 day"),
    ONE_TO_SEVEN_DAYS("ONE_TO_SEVEN_DAYS", "1 to 7 days"),
    ONE_TO_FOUR_WEEKS("ONE_TO_FOUR_WEEKS", "1 to 4 weeks"),
    OVER_ONE_MONTH("OVER_ONE_MONTH", "More than 1 month"),
    NOT_SURE("NOT_SURE", "Not sure")
}

enum class ComplaintStatus(val code: String, val label: String) {
    SUBMITTED("SUBMITTED", "Submitted"),
    UNDER_ASSESSMENT("UNDER_ASSESSMENT", "Under assessment"),
    PRIORITY_QUEUE("PRIORITY_QUEUE", "Priority repair queue"),
    ENGINEER_ASSIGNED("ENGINEER_ASSIGNED", "Engineer assigned"),
    INSPECTION_SCHEDULED("INSPECTION_SCHEDULED", "Inspection scheduled"),
    REPAIR_IN_PROGRESS("REPAIR_IN_PROGRESS", "Repair in progress"),
    RESOLVED("RESOLVED", "Resolved"),
    NEEDS_MORE_INFO("NEEDS_MORE_INFO", "More information needed"),
    CLOSED("CLOSED", "Closed"),
    UNKNOWN("UNKNOWN", "In progress");

    companion object {
        fun fromCode(raw: String?): ComplaintStatus =
            entries.firstOrNull { it.code == raw } ?: UNKNOWN
    }
}
