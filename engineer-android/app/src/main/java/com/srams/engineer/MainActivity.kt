package com.srams.engineer

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.srams.engineer.navigation.EngineerNavHost
import com.srams.shared.ui.theme.SramsTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            SramsTheme {
                EngineerNavHost()
            }
        }
    }
}
