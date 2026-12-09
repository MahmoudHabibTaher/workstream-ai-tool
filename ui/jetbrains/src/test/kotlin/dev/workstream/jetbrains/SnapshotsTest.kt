// Reading `ws snapshot -w`'s paths: the tasks file comes from paths.tasks, never from a guess at watch.
package dev.workstream.jetbrains

import com.google.gson.JsonObject
import com.google.gson.JsonParser
import dev.workstream.jetbrains.logic.Epic
import dev.workstream.jetbrains.logic.Feature
import dev.workstream.jetbrains.logic.ImplementedBy
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SnapshotsTest {
    private fun snap(json: String): JsonObject = JsonParser.parseString(json).asJsonObject

    // watch lists the handoff where the old guess looked, so only paths.tasks can give the right file.
    private val withTasks = snap("""{
        "paths": {"plan": "/p/ws/alpha/PLAN.md", "handoff": "/p/ws/alpha/session_handoff.md",
                  "tasks": "/p/ws/alpha/tasks_list.json", "evidence": {}},
        "watch": ["/p/ws/registry.json", "/p/ws/alpha/session_handoff.md", "/p/ws/alpha/PLAN.md"]
    }""")

    @Test
    fun tasksFileReadsPathsTasks() {
        assertEquals("/p/ws/alpha/tasks_list.json", Snapshots.tasksFile(withTasks))
        assertEquals("/p/ws/alpha/tasks_list.json", Snapshots.view(withTasks).tasksFile)
    }

    @Test
    fun theDocsHoldNoTasksEntry() {
        assertEquals(mapOf("plan" to "/p/ws/alpha/PLAN.md", "handoff" to "/p/ws/alpha/session_handoff.md"),
                     Snapshots.view(withTasks).docs)
    }

    @Test
    fun tasksFileIsNullWithoutPathsTasks() {
        val without = snap("""{
            "paths": {"plan": "/p/ws/alpha/PLAN.md", "evidence": {}},
            "watch": ["/p/ws/registry.json", "/p/ws/alpha/tasks_list.json", "/p/ws/alpha/PLAN.md"]
        }""")
        assertNull(Snapshots.tasksFile(without))
        assertNull(Snapshots.view(without).tasksFile)
        assertNull(Snapshots.tasksFile(snap("{}")))
    }

    // EV-08 C1: an epic and its features carry the CLI's statuses, spec and offers as printed.
    @Test
    fun anEpicWithTwoFeaturesParsesWithTheirStatusesSpecsAndOffers() {
        val epics = Snapshots.epics(snap("""{"epics": [{
            "id": "core", "title": "Core", "summary": "The core", "status": "active", "storedStatus": "planned",
            "workstreams": ["w1"], "spec": "epics/core/EPIC.md", "statusChoices": ["proposed", "dropped"],
            "linkable": ["w2"], "unlinkable": [],
            "features": [
              {"id": "login", "ref": "core/login", "title": "Login", "status": "done", "storedStatus": "done",
               "workstreams": ["w1"], "spec": "epics/core/login.md", "statusChoices": [], "linkable": ["w2"],
               "unlinkable": ["w1"], "implementedBy": [{"workstream": "w1", "commit": "abc1234def"}]},
              {"id": "other", "ref": "core/other", "status": "proposed", "storedStatus": "proposed",
               "workstreams": [], "spec": "epics/core/other.md", "statusChoices": ["planned", "dropped"],
               "linkable": ["w1", "w2"], "unlinkable": [], "implementedBy": [{"workstream": "w0", "commit": null}]}
            ]}]}"""))
        assertEquals(1, epics.size)
        val core = epics.single()
        assertEquals(Epic(id = "core", title = "Core", summary = "The core", status = "active", storedStatus = "planned",
                          workstreams = listOf("w1"), spec = "epics/core/EPIC.md", statusChoices = listOf("proposed", "dropped"),
                          linkable = listOf("w2"), unlinkable = listOf(), features = core.features), core)
        assertEquals("core", core.ref)
        assertEquals(listOf(
            Feature(id = "login", ref = "core/login", title = "Login", status = "done", storedStatus = "done",
                    workstreams = listOf("w1"), spec = "epics/core/login.md", statusChoices = listOf(), linkable = listOf("w2"),
                    unlinkable = listOf("w1"), implementedBy = listOf(ImplementedBy("w1", "abc1234def"))),
            Feature(id = "other", ref = "core/other", status = "proposed", storedStatus = "proposed",
                    workstreams = listOf(), spec = "epics/core/other.md", statusChoices = listOf("planned", "dropped"),
                    linkable = listOf("w1", "w2"), unlinkable = listOf(), implementedBy = listOf(ImplementedBy("w0", null))),
        ), core.features)
        assertEquals(listOf<Epic>(), Snapshots.epics(snap("{}")))
    }
}
