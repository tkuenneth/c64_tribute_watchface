package com.thomaskuenneth.c64watchface

import androidx.activity.ComponentActivity
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.core.content.edit
import androidx.preference.PreferenceManager
import com.thomaskuenneth.common.C64
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class FullscreenTest {

    @get:Rule
    val composeTestRule = createAndroidComposeRule<ComponentActivity>()

    private val toggles = mutableListOf<Boolean>()

    private fun showFace(fullscreen: Boolean) {
        val preferences = PreferenceManager.getDefaultSharedPreferences(composeTestRule.activity)
        preferences.edit { clear() }
        val c64 = C64(composeTestRule.activity, preferences).apply {
            centerHorizontally = false
            setup()
        }
        composeTestRule.setContent {
            AppTheme {
                WatchFaceScreen(
                    c64 = c64,
                    hintAcknowledged = true,
                    fullscreen = fullscreen,
                    onFullscreen = toggles::add,
                    onHintAcknowledged = {},
                    onNavigateSettings = {},
                    onNavigateInfo = {}
                )
            }
        }
        composeTestRule.waitForIdle()
    }

    @Test
    fun fullscreenLeavesNoBar() {
        showFace(fullscreen = true)

        composeTestRule.onNodeWithContentDescription("Settings").assertDoesNotExist()
    }

    @Test
    fun theBarIsThereWhenTheScreenIsNotFullscreen() {
        showFace(fullscreen = false)

        composeTestRule.onNodeWithContentDescription("Settings").assertIsDisplayed()
    }

    @Test
    fun tappingTheFaceAsksForTheOppositeState() {
        showFace(fullscreen = false)

        composeTestRule.onRoot().performClick()
        composeTestRule.waitForIdle()

        assertEquals("the tap did not ask for fullscreen", listOf(true), toggles)
    }

    @Test
    fun aStoredFullscreenReachesTheAppOnStart() {
        PreferenceManager.getDefaultSharedPreferences(composeTestRule.activity).edit {
            clear()
            putBoolean(PREFS_FULLSCREEN, true)
            putBoolean(PREFS_HINT_ACKNOWLEDGED, true)
        }
        val viewModel = WatchFaceViewModel(composeTestRule.activity.application)
        composeTestRule.setContent { AppTheme { MainAppScreen(viewModel) } }
        composeTestRule.waitForIdle()

        composeTestRule.onNodeWithContentDescription("Settings").assertDoesNotExist()
    }

    @Test
    fun tappingAFullscreenFaceAsksToLeaveIt() {
        showFace(fullscreen = true)

        composeTestRule.onRoot().performClick()
        composeTestRule.waitForIdle()

        assertEquals("the tap did not ask to leave fullscreen", listOf(false), toggles)
    }
}
