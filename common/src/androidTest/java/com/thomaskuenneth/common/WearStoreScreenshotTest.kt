package com.thomaskuenneth.common

import android.graphics.BitmapFactory
import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Direction
import androidx.test.uiautomator.StaleObjectException
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.UiObject2
import androidx.test.uiautomator.Until
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.After
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.util.regex.Pattern
import kotlin.math.abs

private const val TIMEOUT = 8_000L
private val FACE_SHOWS_THE_TIME = Pattern.compile(""".*\d{1,2}:\d{2}.*""", Pattern.DOTALL)
private const val EDIT_OFF_CENTRE = 0.05
private const val BLINK_PERIOD_MILLIS = 666L
private const val CURSOR_RED = 90
private const val CURSOR_BLUE = 150
private const val CURSOR_BLOCK = 24
private const val CURSOR_AREA_TOP = 240
private const val SHOT_ATTEMPTS = 8
private const val FACE_PACKAGE = "com.thomaskuenneth.c64watchface.debug"

private data class EditorLabels(
    val seconds: String,
    val secondsShow: String,
    val secondsHide: String,
    val date: String,
    val dateShow: String,
    val dateHide: String,
    val capitals: String,
    val capitalsOnly: String,
    val capitalsMixed: String,
)

private fun editorLabels(): EditorLabels {
    val face = InstrumentationRegistry.getInstrumentation().context
        .createPackageContext(FACE_PACKAGE, 0)
    fun string(name: String): String {
        val id = face.resources.getIdentifier(name, "string", FACE_PACKAGE)
        check(id != 0) { "Missing string resource '$name' in $FACE_PACKAGE" }
        return face.getString(id)
    }
    return EditorLabels(
        seconds = string("config_seconds"),
        secondsShow = string("config_seconds_show"),
        secondsHide = string("config_seconds_hide"),
        date = string("config_date"),
        dateShow = string("config_date_show"),
        dateHide = string("config_date_hide"),
        capitals = string("config_uppercase"),
        capitalsOnly = string("config_uppercase_only"),
        capitalsMixed = string("config_uppercase_mixed"),
    )
}

@RunWith(AndroidJUnit4::class)
class WearStoreScreenshotTest {

    private val device: UiDevice =
        UiDevice.getInstance(InstrumentationRegistry.getInstrumentation())

    private val output = File(
        InstrumentationRegistry.getArguments().getString("additionalTestOutputDir")
            ?: InstrumentationRegistry.getInstrumentation().context
                .getExternalFilesDir(null)?.absolutePath.orEmpty(),
        "wear-store-screenshots",
    )

    private val labels: EditorLabels by lazy { editorLabels() }

    @Before
    fun prepareTheWatch() {
        output.deleteRecursively()
        output.mkdirs()
        unplugTheCharger()
        File(output, "device-locale.txt").writeText(deviceLocale())
    }

    @After
    fun restoreTheWatch() {
        choose(labels.seconds, labels.secondsHide)
        choose(labels.date, labels.dateHide)
        choose(labels.capitals, labels.capitalsMixed)
        unplugTheCharger()
    }

    private fun deviceLocale(): String =
        device.executeShellCommand("cmd locale get-device-locale").trim()

    private fun unplugTheCharger() {
        device.executeShellCommand("dumpsys battery unplug")
        device.executeShellCommand("dumpsys battery set level 100")
    }

    private fun assertNoChargingIndicator() {
        val battery = device.executeShellCommand("dumpsys battery")
        assertTrue(
            "the watch reports itself as charging, which puts a power symbol on the face",
            battery.contains("AC powered: false") &&
                battery.contains("USB powered: false"),
        )
        assertTrue(
            "the watch does not report the full battery this run set, so the shot can carry a warning",
            battery.contains("level: 100"),
        )
    }

    @Test
    fun captureTheStoreScreenshots() {
        choose(labels.seconds, labels.secondsHide)
        choose(labels.date, labels.dateHide)
        choose(labels.capitals, labels.capitalsMixed)
        shoot("01")

        choose(labels.seconds, labels.secondsShow)
        choose(labels.date, labels.dateShow)
        choose(labels.capitals, labels.capitalsOnly)
        shoot("02")

        shootEditor("03", labels.seconds)
        shootEditor("04", labels.date)
        shootEditor("05", labels.capitals)

        val captured = output.listFiles().orEmpty().map { it.name }.sorted()
        assertEquals(
            listOf("01.png", "02.png", "03.png", "04.png", "05.png", "device-locale.txt"),
            captured,
        )
    }

    private fun watchFace() {
        if (!device.isScreenOn) {
            device.wakeUp()
            device.waitForIdle()
        }
        repeat(3) {
            if (device.hasObject(By.desc(FACE_SHOWS_THE_TIME))) return
            device.pressHome()
            device.wait(Until.hasObject(By.desc(FACE_SHOWS_THE_TIME)), TIMEOUT)
        }
        assertTrue(
            "the watch face never came to the front",
            device.hasObject(By.desc(FACE_SHOWS_THE_TIME)),
        )
    }

    private fun openEditor() {
        watchFace()
        val face = device.findObject(By.desc(FACE_SHOWS_THE_TIME))
        assertNotNull("no watch face on screen", face)
        face.longClick()
        device.wait(Until.hasObject(By.clazz("android.widget.Button")), TIMEOUT)
        val edit = requireNotNull(editButton()) {
            "the watch face picker offers no button centred under the face"
        }
        edit.click()
        val deadline = System.currentTimeMillis() + TIMEOUT
        while (currentSetting() == null && System.currentTimeMillis() < deadline) {
            device.waitForIdle()
        }
    }

    private fun editButton(): UiObject2? {
        val centre = device.displayWidth / 2
        return device.findObjects(By.clazz("android.widget.Button"))
            .filter { button -> button.visibleBounds.centerY() > device.displayHeight / 2 }
            .filter { button ->
                abs(button.visibleBounds.centerX() - centre) < device.displayWidth * EDIT_OFF_CENTRE
            }
            .minByOrNull { button -> abs(button.visibleBounds.centerX() - centre) }
    }

    private val settings: List<String> by lazy {
        listOf(labels.seconds, labels.date, labels.capitals)
    }

    private fun settingOf(description: String): String? =
        settings.firstOrNull { setting -> description.trim().endsWith(setting) }

    private fun chip(): UiObject2? = try {
        device.findObjects(By.clickable(true))
            .firstOrNull { candidate ->
                val description = candidate.contentDescription.orEmpty()
                !candidate.text.isNullOrEmpty() &&
                    description.startsWith(candidate.text) &&
                    settingOf(description) != null
            }
    } catch (_: StaleObjectException) {
        null
    }

    private fun currentSetting(): String? = try {
        chip()?.contentDescription?.let(::settingOf)
    } catch (_: StaleObjectException) {
        null
    }

    private fun pageSwipe(forward: Boolean) {
        val pager = device.findObject(By.scrollable(true))
        assertNotNull("the editor has no pager", pager)
        pager.fling(if (forward) Direction.LEFT else Direction.RIGHT)
        device.waitForIdle()
    }

    private fun onPage(setting: String, act: () -> Unit) {
        openEditor()
        repeat(3) {
            if (currentSetting() == null) openEditor()
            pageSwipe(forward = false)
        }
        if (currentSetting() == null) openEditor()
        repeat(4) {
            if (currentSetting() == setting) {
                act()
                device.pressBack()
                watchFace()
                return
            }
            pageSwipe(forward = true)
        }
        device.dumpWindowHierarchy(File(output, "seek_$setting.xml"))
        throw AssertionError("the editor never showed the page for $setting, saw ${currentSetting()}")
    }

    private fun choose(setting: String, option: String) = onPage(setting) {
        val chip = requireNotNull(chip()) { "no chip for $setting" }
        chip.click()
        val row = device.wait(Until.findObject(By.text(option)), TIMEOUT)
        assertNotNull("'$option' is not offered for $setting", row)
        row.click()
        device.waitForIdle()
    }

    private fun shoot(name: String) {
        watchFace()
        assertNoChargingIndicator()
        val shot = File(output, "$name.png")
        repeat(SHOT_ATTEMPTS) {
            device.takeScreenshot(shot)
            if (hasLitCursor(shot)) return
            SystemClock.sleep(BLINK_PERIOD_MILLIS / 3)
        }
        throw AssertionError("the cursor block is not lit in $name")
    }

    private fun shootEditor(name: String, setting: String) = onPage(setting) {
        assertNoChargingIndicator()
        device.takeScreenshot(File(output, "$name.png"))
    }

    private fun hasLitCursor(file: File): Boolean {
        val shot = BitmapFactory.decodeFile(file.absolutePath)
        val light = Array(shot.height) { y ->
            BooleanArray(shot.width) { x ->
                val pixel = shot.getPixel(x, y)
                ((pixel shr 16) and 0xFF) > CURSOR_RED && (pixel and 0xFF) > CURSOR_BLUE
            }
        }
        shot.recycle()
        for (top in CURSOR_AREA_TOP until light.size - CURSOR_BLOCK) {
            for (left in 0 until light[top].size / 2 - CURSOR_BLOCK) {
                if ((0 until CURSOR_BLOCK).all { row ->
                        (0 until CURSOR_BLOCK).all { column -> light[top + row][left + column] }
                    }
                ) {
                    return true
                }
            }
        }
        return false
    }

}
