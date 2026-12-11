package com.srams.app.citizen.data.mock

/**
 * SAMPLE DATA FOR UI PREVIEW ONLY (Stage 2).
 * Do not use these hardcoded lists in Stage 3+; backend endpoints replace them.
 */

data class SampleTimelineEntry(
    val status: ComplaintStatus,
    val timestamp: String,
    val note: String
)

data class SampleComplaint(
    val id: String,
    val referenceNumber: String,
    val problemType: ProblemType,
    val duration: ProblemDuration,
    val status: ComplaintStatus,
    val submittedAt: String,
    val lastUpdated: String,
    val departmentName: String,
    val locationSummary: String,
    val description: String,
    val photoCount: Int,
    val timeline: List<SampleTimelineEntry>
)

data class SampleCitizenProfile(
    val name: String,
    val email: String,
    val phone: String
)

data class SampleDepartment(
    val id: String,
    val name: String,
    val corporationName: String,
    val isActive: Boolean = true
)

object SampleData {
    val citizenProfile = SampleCitizenProfile(
        name = "Aarav Sharma",
        email = "aarav.sharma@example.com",
        phone = "+91 98765 43210"
    )

    // Sample data for UI only; newest first
    val complaints: List<SampleComplaint> = listOf(
        SampleComplaint(
            id = "cmp-104",
            referenceNumber = "SRAMS-2026-0104",
            problemType = ProblemType.POTHOLE,
            duration = ProblemDuration.ONE_TO_SEVEN_DAYS,
            status = ComplaintStatus.REPAIR_IN_PROGRESS,
            submittedAt = "09 Dec 2026, 09:15 AM",
            lastUpdated = "09 Dec 2026, 02:30 PM",
            departmentName = "Public Works Road Maintenance",
            locationSummary = "Near Sector 14 Main Market, Ward 8",
            description = "Deep pothole near bus stop causing slow traffic and two-wheeler skids.",
            photoCount = 2,
            timeline = listOf(
                SampleTimelineEntry(ComplaintStatus.SUBMITTED, "09 Dec 2026, 09:15 AM", "Complaint registered by citizen."),
                SampleTimelineEntry(ComplaintStatus.UNDER_ASSESSMENT, "09 Dec 2026, 10:40 AM", "Reviewed by department desk."),
                SampleTimelineEntry(ComplaintStatus.ENGINEER_ASSIGNED, "09 Dec 2026, 12:10 PM", "Assigned to ward field engineer."),
                SampleTimelineEntry(ComplaintStatus.REPAIR_IN_PROGRESS, "09 Dec 2026, 02:30 PM", "Patch crew dispatched to site.")
            )
        ),
        SampleComplaint(
            id = "cmp-103",
            referenceNumber = "SRAMS-2026-0103",
            problemType = ProblemType.WATERLOGGING,
            duration = ProblemDuration.ONE_TO_FOUR_WEEKS,
            status = ComplaintStatus.INSPECTION_SCHEDULED,
            submittedAt = "07 Dec 2026, 04:45 PM",
            lastUpdated = "08 Dec 2026, 11:20 AM",
            departmentName = "Stormwater & Carriageway Division",
            locationSummary = "Station Cross Road Junction",
            description = "Standing water across the left lane after light rain.",
            photoCount = 3,
            timeline = listOf(
                SampleTimelineEntry(ComplaintStatus.SUBMITTED, "07 Dec 2026, 04:45 PM", "Complaint registered by citizen."),
                SampleTimelineEntry(ComplaintStatus.UNDER_ASSESSMENT, "08 Dec 2026, 09:30 AM", "Drainage gradient flagged."),
                SampleTimelineEntry(ComplaintStatus.INSPECTION_SCHEDULED, "08 Dec 2026, 11:20 AM", "Site inspection scheduled.")
            )
        ),
        SampleComplaint(
            id = "cmp-102",
            referenceNumber = "SRAMS-2026-0102",
            problemType = ProblemType.ROAD_CRACK,
            duration = ProblemDuration.OVER_ONE_MONTH,
            status = ComplaintStatus.PRIORITY_QUEUE,
            submittedAt = "04 Dec 2026, 11:05 AM",
            lastUpdated = "05 Dec 2026, 03:00 PM",
            departmentName = "Public Works Road Maintenance",
            locationSummary = "College Avenue Northbound",
            description = "Longitudinal cracking widening along heavy vehicle lane.",
            photoCount = 1,
            timeline = listOf(
                SampleTimelineEntry(ComplaintStatus.SUBMITTED, "04 Dec 2026, 11:05 AM", "Complaint registered by citizen."),
                SampleTimelineEntry(ComplaintStatus.PRIORITY_QUEUE, "05 Dec 2026, 03:00 PM", "Added to priority resurfacing queue.")
            )
        ),
        SampleComplaint(
            id = "cmp-101",
            referenceNumber = "SRAMS-2026-0101",
            problemType = ProblemType.UNEVEN_SURFACE,
            duration = ProblemDuration.LESS_THAN_1_DAY,
            status = ComplaintStatus.RESOLVED,
            submittedAt = "29 Nov 2026, 08:20 AM",
            lastUpdated = "02 Dec 2026, 05:10 PM",
            departmentName = "Civil Infrastructure Wing",
            locationSummary = "Civic Hospital Gate 2",
            description = "Manhole cover settled below road level.",
            photoCount = 2,
            timeline = listOf(
                SampleTimelineEntry(ComplaintStatus.SUBMITTED, "29 Nov 2026, 08:20 AM", "Complaint registered by citizen."),
                SampleTimelineEntry(ComplaintStatus.REPAIR_IN_PROGRESS, "01 Dec 2026, 10:00 AM", "Re-leveling work started."),
                SampleTimelineEntry(ComplaintStatus.RESOLVED, "02 Dec 2026, 05:10 PM", "Surface leveled and verified.")
            )
        )
    )

    // TODO: Replace with backend API calls in Stage 3 / Stage 6
    val states = listOf("Maharashtra", "Gujarat", "Karnataka")
    val districtsByState = mapOf(
        "Maharashtra" to listOf("Pune", "Mumbai Suburban", "Nagpur"),
        "Gujarat" to listOf("Ahmedabad", "Surat", "Vadodara"),
        "Karnataka" to listOf("Bengaluru Urban", "Mysuru", "Hubballi-Dharwad")
    )
    val corporationsByDistrict = mapOf(
        "Pune" to listOf("Pune Municipal Corporation", "Pimpri-Chinchwad Municipal Corporation"),
        "Mumbai Suburban" to listOf("Brihanmumbai Municipal Corporation"),
        "Nagpur" to listOf("Nagpur Municipal Corporation"),
        "Ahmedabad" to listOf("Ahmedabad Municipal Corporation"),
        "Surat" to listOf("Surat Municipal Corporation"),
        "Vadodara" to listOf("Vadodara Municipal Corporation"),
        "Bengaluru Urban" to listOf("Bruhat Bengaluru Mahanagara Palike"),
        "Mysuru" to listOf("Mysuru City Corporation"),
        "Hubballi-Dharwad" to listOf("Hubballi-Dharwad Municipal Corporation")
    )
    val departments = listOf(
        SampleDepartment("dept-1", "Public Works Road Maintenance", "Pune Municipal Corporation", true),
        SampleDepartment("dept-2", "Stormwater & Carriageway Division", "Pune Municipal Corporation", true),
        SampleDepartment("dept-3", "Civil Infrastructure Wing", "Pimpri-Chinchwad Municipal Corporation", true),
        SampleDepartment("dept-4", "Legacy Highway Cell (Inactive Demo)", "Nagpur Municipal Corporation", false)
    )
    val sampleReportPhotos = listOf("Road Overview Photo", "Close-up Damage Photo", "Side Angle Photo")
}
