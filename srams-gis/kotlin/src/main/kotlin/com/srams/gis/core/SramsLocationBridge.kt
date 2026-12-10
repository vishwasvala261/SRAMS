package com.srams.gis.core

import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

enum class AndroidLocationPermissionState {
    NOT_REQUESTED,
    COARSE_ONLY,
    FINE_GRANTED,
    DENIED
}

data class GpsLocationReading(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Double? = null,
    val bearingDegrees: Double? = null,
    val provider: String = "fused"
) {
    fun isValidWgs84(): Boolean =
        latitude.isFinite() &&
            longitude.isFinite() &&
            latitude in -90.0..90.0 &&
            longitude in -180.0..180.0 &&
            (accuracyMeters == null || (accuracyMeters.isFinite() && accuracyMeters >= 0.0)) &&
            (bearingDegrees == null || (bearingDegrees.isFinite() && bearingDegrees in 0.0..360.0))
}

object SramsLocationBridge {
    const val DEFAULT_MAX_GPS_ACCURACY_M = 50.0

    fun isUsableForRoadMatch(reading: GpsLocationReading, maxAccuracyM: Double = DEFAULT_MAX_GPS_ACCURACY_M): Boolean {
        if (!reading.isValidWgs84()) return false
        val acc = reading.accuracyMeters ?: return true
        return acc <= maxAccuracyM
    }

    fun haversineDistanceMeters(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val earthRadiusM = 6_371_000.0
        val dLat = Math.toRadians(lat2 - lat1)
        val dLon = Math.toRadians(lon2 - lon1)
        val a = sin(dLat / 2) * sin(dLat / 2) +
            cos(Math.toRadians(lat1)) * cos(Math.toRadians(lat2)) * sin(dLon / 2) * sin(dLon / 2)
        val c = 2 * atan2(sqrt(a), sqrt(1 - a))
        return earthRadiusM * c
    }
}
