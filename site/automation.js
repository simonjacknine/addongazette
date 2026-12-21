"use strict";

const GazetteAutomation = ({el, download, copy, feedback}) => {
    let previousPlan, bigwigsSource, route;
    const sourceSelect = el("workflowSource");

    function selectRoute(key) {
        route = key;
        const hash = "#" + key;
        const bigwigs = key === "bigwigs";
        const existing = key === "existing";
        const [title, accent] = existing ? ["Add", "two steps."] :
            bigwigs ? ["BigWigs", "Packager."] : ["New", "workflow."];
        el("workflowTitle").textContent = title;
        el("workflowAccent").textContent = accent;
        for (const link of document.querySelectorAll("#buildStep, [data-automate]")) link.href = hash;
        for (const link of el("workflowPackager").querySelectorAll("a")) {
            if (link.hash === hash) link.setAttribute("aria-current", "page");
            else link.removeAttribute("aria-current");
        }
        // The new-workflow preview and the inline editing paths share the same copy controls.
        el(key === "workflow" ? "jobDialogSlot" : "inlineSteps").append(el("jobGuide"));
        el("reviewSteps").hidden = key !== "workflow";
        el("workflowDownloads").hidden = el("sourceSetting").hidden = existing;
        el("standardPaths").hidden = bigwigs;
        el("bigwigsPaths").hidden = !bigwigs;
        if (existing) return; // A tagged changelog, independent of the last full workflow source.
        for (const id of ["bigwigsLog", "bigwigsProvider"]) el(id).hidden = el(id).disabled = !bigwigs;
        if (sourceSelect.selectedOptions[0].disabled) {
            bigwigsSource = sourceSelect.value;
            sourceSelect.value = "changelog";
        } else if (bigwigs && bigwigsSource) {
            sourceSelect.value = bigwigsSource;
            bigwigsSource = "";
        }
    }

    function updatePlan({bigwigs, source, checkedIn, changelog, tag, folder, sequence, channel, locale, optionalDependency}) {
        const input = {
            changelog: changelog || "Changelog path",
            github: "GitHub release notes",
            tag: "Annotated Git tag",
            provider: "Checked-in Lua",
            bigwigs: changelog || "BigWigs commits"
        };
        el("workflowInput").textContent = input[source];
        el("workflowTrigger").textContent = source === "github" ? "On release" :
            sequence || checkedIn ? "On tag" : "Tag " + tag;
        el("workflowOperation").textContent = checkedIn ? "Validate" : "Generate";
        el("workflowArchive").textContent = bigwigs ? ".release/*.zip" : folder + ".zip";
        el("workflowVerify").textContent = bigwigs ? "Verify all ZIPs" : "Verify";
        const relation = bigwigs && optionalDependency ? " · Optional dependency" : "";
        el("workflowSummary").textContent = (locale || "Locale") + " · " + channel + relation;
        el("workflowExisting").href = "https://github.com/simonjacknine/addongazette/blob/main/docs/" +
            (bigwigs ? "BIGWIGS.md#add-gazette-to-a-release-job" : "GENERATION.md#add-to-an-existing-build");

        // Animate a new route through the build once, never on every keystroke.
        const plan = [bigwigs, source, sequence].join("/");
        if (plan === previousPlan) return;
        previousPlan = plan;
        if (!GazetteScene.moving()) return;
        Array.from(el("workflowPlan").children).forEach((row, i) => {
            row.animate?.([{opacity: 0.3, transform: "translateY(-8px)"}, {opacity: 1, transform: "none"}],
                {duration: 320, delay: i * 95, easing: "ease-out", fill: "backwards"});
        });
    }

    function showJobSteps(steps, addon, bigwigs, checkedIn) {
        // null means a full workflow is needed. Leave path controls available during input errors.
        const inline = route !== "workflow" && steps !== null;
        el("workflow").classList.toggle("inlineJob", inline);
        el("workflowPaths").hidden = el("relationHint").hidden = !inline;
        el("planTitle").hidden = el("workflowPlan").hidden = el("workflowInstall").hidden = inline;
        el("bigwigsAlternative").hidden = !(inline && bigwigs);
        const setup = el("tocSetup");
        if (inline && setup.parentElement !== el("jobSetup")) el("jobSetup").append(setup);
        if (!inline && setup.parentElement !== el("workflowInstall")) el("workflowTip").before(setup);
        el("jobRequirements").hidden = !inline;
        el("jobRequirements").textContent = "Use a clean Linux job with Python 3.12 and Node 24. " +
            (checkedIn ? "Match the packaged version to your provider." :
                "Match a trusted tag like v1.2.3 to a changelog heading like ## 1.2.3.");
        el("copyWorkflowBefore").disabled = el("copyWorkflowAfter").disabled = !steps || !addon;
        el("jumpToSteps").hidden = !inline || !steps || !addon;
        el("workflowSnippets").hidden = !steps;
        el("workflowBefore").textContent = steps?.before || "";
        el("workflowAfter").textContent = steps?.after || "";
        el("workflowJobHint").textContent = steps === null
            ? "These settings need more than two steps. Use the complete workflow."
            : !steps ? "Check your settings to preview the two steps."
            : !addon ? "Example for MyAddon. Enter your addon folder to copy both steps."
            : "Align both blocks with the other steps in your release job.";
        el("workflowStage").textContent = bigwigs
            ? "Check out with fetch-depth: 0. Run in the package root with .pkgmeta."
            : "Stage your addon with the final version in its TOC.";
        el("workflowPackage").textContent = bigwigs
            ? "BigWigs Packager · args: -d to skip uploads"
            : "Your ZIP step · Include GazetteProvider.lua";
        el("workflowUpload").textContent = bigwigs
            ? "Keep -d enabled. Use a separate uploader for the ZIPs that passed."
            : "Test with uploads off. Then publish the exact ZIP that passed.";
    }

    function workflow() {
        function mappings(id) {
            const result=Object.create(null);
            for (const line of el(id).value.split("\n")) {
                if (!line.trim()) continue;
                const match=line.trim().match(/^([a-z]{2}[A-Z]{2})=(.+)$/);
                if (!match || Object.hasOwn(result,match[1])) throw Error("Use one unique locale=value per line.");
                result[match[1]]=match[2];
            }
            return result;
        }
        const bigwigs=route==="bigwigs";
        const existing=route==="existing";
        const packager=bigwigs ? "bigwigs" : "standalone";
        const source=existing ? "changelog" : sourceSelect.value;
        const checkedIn=source==="provider";
        const idStrategy=bigwigs && !checkedIn ? el("workflowIds").value : "numeric";
        const sequence=idStrategy==="sequence";
        el("bigwigsSettings").hidden=el("bigwigsGuide").hidden=!bigwigs;
        el("workflowLocaleLabel").textContent=checkedIn ? "Test locale" : "Content language";
        el("idSetting").hidden=el("workflowLanguages").hidden=checkedIn;
        const optionalDependency=!bigwigs || el("workflowDependency").checked;
        el("workflowMetadata").textContent="plain-copy:\n  - GazetteProvider.lua"+
            (optionalDependency ? "\noptional-dependencies:\n  - addon-gazette" : "");
        el("sequenceSettings").hidden=el("sequenceWarning").hidden=!sequence;
        el("suffixSetting").hidden=el("suffixTitle").hidden=route!=="workflow";
        el("folderHint").textContent=bigwigs
            ? "Match your .pkgmeta package name."
            : "Match the top-level folder and its TOC filename.";
        const addon=el("workflowAddon").value.trim();
        const locale=el("workflowLocale").value.trim();
        const changelog=el(source==="bigwigs" ? "workflowCommitFile" : "workflowLog").value.trim();
        el("changelogSettings").hidden = el("formatSetting").hidden = source!=="changelog";
        el("workflowDraft").hidden = source !== "changelog" || !el("returnDraft").dataset.origin;
        el("commitSetting").hidden = source!=="bigwigs";
        el("sourceHint").hidden = source==="changelog";
        el("sourceHint").textContent = checkedIn
            ? "Validate a trusted Lua file already in Git. Its existing release IDs and translations stay intact."
            : source === "bigwigs"
                ? "Use commit titles or supply an existing BigWigs changelog."
                : "Each build includes one release. Use a changelog for history.";
        const suffix = route==="workflow" ? el("workflowSuffix").value.trim() : "";
        const channel=el("workflowChannel").value;
        const fixed=channel==="fixed";
        const actionRef=fixed ? el("workflowPin").value.trim() : channel;
        el("workflowPinSetting").hidden=!fixed;
        el("workflowChannelLabel").textContent=fixed ? "Fixed" : "@"+channel;
        el("workflowUpdateHint").textContent=fixed
            ? "Only a full commit SHA guarantees an immutable version. Check that the release supports your selected options."
            : channel==="v1" ? "Get compatible 1.x updates on the next build. Switch major versions manually."
            : "Get tested stable releases on your next build. Your addon version and release tags stay yours.";
        const stagedToc = existing ? el("workflowStagedToc").value : "";
        const archivePath = bigwigs ? el("workflowBigWigsZip").value : existing ? el("workflowZip").value : "";
        const previewFolder = addon || "MyAddon";
        el("workflowStagedToc").placeholder = "dist/"+previewFolder+"/"+previewFolder+".toc";
        el("workflowZip").placeholder = "dist/"+previewFolder+".zip";
        el("pathSummary").textContent = stagedToc || archivePath ? "Custom" : bigwigs ? ".release/*.zip" : "dist/";
        let yaml = "", steps;
        try {
            if (fixed && !GazetteWorkflow.isFixedRef(actionRef)) throw Error("Enter a Gazette Action tag like v1.4.2 or a full commit SHA.");
            const settings = {addon:previewFolder,source,locale,changelog,packager,idStrategy,actionRef,
                optionalDependency,initState:sequence && el("workflowInit").checked,
                formatCheck:source==="changelog" ? el("workflowCheck").value : "off",projectId:el("workflowProject").value.trim(),
                tagSuffix:suffix,translations:checkedIn ? {} : mappings("workflowTranslations"),
                aliases:checkedIn ? {} : mappings("workflowAliases")};
            steps = GazetteWorkflow.steps({...settings, stagedToc, archivePath});
            if (!existing && addon) yaml = GazetteWorkflow.build(settings);
            feedback("workflowStatus","");
            el("workflowStatus").classList.remove("err");
        } catch (error) {
            steps = undefined;
            feedback("workflowStatus",error.message);
            el("workflowStatus").classList.add("err");
        }
        const folder = addon && (yaml || steps) ? addon : "MyAddon";
        const tag = sequence ? "release" : "vX.Y.Z" + (yaml ? suffix : "");
        el("workflowPath").textContent=".github/workflows/"+workflowFile();
        el("tocHint").textContent=bigwigs ? "each TOC, e.g." : "";
        el("workflowToc").textContent = (bigwigs ? "" : folder + "/") + folder + ".toc";
        el("sequenceWarning").textContent="This workflow needs write access to store IDs and notes on gazette-state/"+folder+
            ". Only use trusted releases." + (source==="github" ? "" : " It runs on every tag without a slash.");
        el("workflowCommand").textContent = "/gazette check " + folder;
        el("workflowTip").textContent = checkedIn
            ? "Match the packaged version exactly, including any leading v."
            : source === "github"
            ? "Publish a GitHub release with notes for " + (sequence ? "your tag" : tag) + "."
            : source === "tag"
                ? "Use the annotated " + tag + " tag message for your notes."
                : source === "bigwigs"
                    ? (changelog ? "Include the BigWigs Markdown file in your tagged commit."
                        : "Push a " + tag + " tag. BigWigs prepares the commit changelog with -d -z before Gazette reads it.")
                    : "Push a " + tag + " tag matching a changelog entry.";
        updatePlan({bigwigs, source, checkedIn, changelog, tag, folder, sequence,
            channel: el("workflowChannelLabel").textContent, locale, optionalDependency});
        showJobSteps(steps, addon, bigwigs, checkedIn);
        el("yaml").textContent = yaml;
        el("workflowDetails").hidden = el("workflowSave").disabled = el("workflowCopy").disabled = !yaml;
    }
    function workflowFile() {
        return route==="bigwigs" ? "provider-bigwigs.yml" : "provider-generate.yml";
    }

    el("workflow").oninput = event => {
        if (event.target === sourceSelect) bigwigsSource = "";
        workflow();
    };
    el("workflowSave").onclick = () => {
        download(workflowFile(), el("yaml").textContent);
        feedback("workflowStatus", "Save as " + el("workflowPath").textContent + ".");
    };
    el("workflowCopy").onclick = () => copy(el("yaml"), msg => feedback("workflowStatus", msg));
    el("copyWorkflowLine").onclick = () => copy(el("workflowLine"));
    el("jumpToSteps").onclick = () => {
        el("copyWorkflowBefore").focus({preventScroll:true});
        el("jobGuide").scrollIntoView({block:"start"});
    };
    for (const id of ["Before", "After"]) {
        const button = el("copyWorkflow" + id);
        const label = button.querySelector("span");
        const original = label.textContent;
        button.onclick = () => copy(el("workflow" + id), () => {
            label.textContent = "Copied";
            setTimeout(() => label.textContent = original, 1600);
        });
    }
    return {
        enter(key) {
            selectRoute(key);
            workflow();
        }
    };
};
