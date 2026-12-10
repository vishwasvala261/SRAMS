package com.srams.app.citizen.util

/**
 * Plain-language result wrapper for repository calls.
 */
sealed interface AppResult<out T> {
    data class Success<T>(val data: T) : AppResult<T>
    data class Error(val message: String) : AppResult<Nothing>
}
