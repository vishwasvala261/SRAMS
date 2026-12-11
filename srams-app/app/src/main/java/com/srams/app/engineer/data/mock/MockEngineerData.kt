package com.srams.app.engineer.data.mock

object MockEngineerData {
    val profile = EngineerProfile(
        engineerId = "ENG-GJ-014",
        fullName = "Aarav Patel",
        designation = "Civil Engineer",
        departmentId = "GJGN091201",
        departmentName = "Gandhinagar Municipal Roads Department",
        state = "Gujarat",
        district = "Gandhinagar",
        dateOfBirth = "1992-08-14",
        mobileNumber = "+91 98765 43210",
        email = "aarav.patel@srams.gov.in",
        joiningDate = "2020-03-10",
        qualification = "B.E. Civil Engineering"
    )

    val assignments = listOf(
        InspectionAssignment(
            assignmentId = "ASGN-26GJ-0012",
            roadId = "GJ-GN-RD-104",
            roadName = "Sector 11 Main Road",
            location = "Near Central Bus Stand, Sector 11",
            deadlineDisplay = "15 Dec 2026, 05:00 PM",
            deadlineInput = "2026-12-15T17:00",
            status = "Pending",
            deadlineStatus = "Upcoming",
            activeDraftId = null,
            assignedEngineerId = "ENG-GJ-014"
        ),
        InspectionAssignment(
            assignmentId = "ASGN-26GJ-0011",
            roadId = "GJ-GN-RD-088",
            roadName = "Infocity Approach Stretch",
            location = "K-5 Circle to Infocity Gate 2",
            deadlineDisplay = "12 Dec 2026, 02:00 PM",
            deadlineInput = "2026-12-12T14:00",
            status = "Pending",
            deadlineStatus = "Missed",
            activeDraftId = "INSP-26GJ-0005",
            startedAt = "2026-12-10T11:20:00",
            assignedEngineerId = "ENG-GJ-014"
        ),
        InspectionAssignment(
            assignmentId = "ASGN-26GJ-0009",
            roadId = "GJ-GN-RD-042",
            roadName = "CH-3 Link Avenue",
            location = "Sector 7 Junction to CH-3 Circle",
            deadlineDisplay = "08 Dec 2026, 06:00 PM",
            deadlineInput = "2026-12-08T18:00",
            status = "Completed",
            deadlineStatus = "On Time",
            completedReportId = "INSP-26GJ-0002",
            assignedEngineerId = "ENG-GJ-014"
        )
    )

    val inspections = listOf(
        InspectionSummary(
            inspectionId = "INSP-26GJ-0005",
            assignmentId = "ASGN-26GJ-0011",
            roadId = "GJ-GN-RD-088",
            roadName = "Infocity Approach Stretch",
            roadLocation = "K-5 Circle to Infocity Gate 2",
            status = "DRAFT",
            inspectionDate = "2026-12-10",
            inspectionTime = "11:20",
            photoCount = 3,
            recommendedPriority = "High"
        ),
        InspectionSummary(
            inspectionId = "INSP-26GJ-0002",
            assignmentId = "ASGN-26GJ-0009",
            roadId = "GJ-GN-RD-042",
            roadName = "CH-3 Link Avenue",
            roadLocation = "Sector 7 Junction to CH-3 Circle",
            status = "SUBMITTED",
            inspectionDate = "2026-12-07",
            inspectionTime = "15:40",
            photoCount = 6,
            recommendedPriority = "Immediate"
        ),
        InspectionSummary(
            inspectionId = "INSP-26GJ-0001",
            assignmentId = null,
            roadId = "GJ-GN-RD-019",
            roadName = "Gh-4 Underpass Service Lane",
            roadLocation = "Eastbound Service Lane, KM 1.2",
            status = "SUBMITTED",
            inspectionDate = "2026-12-04",
            inspectionTime = "10:05",
            photoCount = 5,
            recommendedPriority = "Moderate"
        )
    )

    val notifications = listOf(
        EngineerNotification(
            notificationId = "NOTIF-101",
            title = "New Inspection Assigned",
            message = "ASGN-26GJ-0012 scheduled for Sector 11 Main Road (GJ-GN-RD-104).",
            timestamp = "Today, 09:30 AM",
            unread = true,
            actionUrl = "engineer/inspections/scheduled"
        ),
        EngineerNotification(
            notificationId = "NOTIF-100",
            title = "Draft Saved",
            message = "Draft INSP-26GJ-0005 saved for Infocity Approach Stretch.",
            timestamp = "Today, 11:25 AM",
            unread = true,
            actionUrl = "engineer/inspections"
        ),
        EngineerNotification(
            notificationId = "NOTIF-098",
            title = "Report Submitted",
            message = "Inspection INSP-26GJ-0002 submitted for CH-3 Link Avenue.",
            timestamp = "07 Dec 2026",
            unread = false,
            actionUrl = "engineer/inspections"
        )
    )

    val recentActivities = listOf(
        RecentActivityItem(
            id = "ACT-001",
            title = "Draft saved for GJ-GN-RD-088",
            detail = "INSP-26GJ-0005 • 3 photographs attached",
            timestamp = "Today, 11:20 AM"
        ),
        RecentActivityItem(
            id = "ACT-002",
            title = "Inspection INSP-26GJ-0002 submitted",
            detail = "CH-3 Link Avenue • Priority: Immediate",
            timestamp = "07 Dec 2026"
        ),
        RecentActivityItem(
            id = "ACT-003",
            title = "Independent inspection completed",
            detail = "INSP-26GJ-0001 • Gh-4 Underpass Service Lane",
            timestamp = "04 Dec 2026"
        )
    )
}
