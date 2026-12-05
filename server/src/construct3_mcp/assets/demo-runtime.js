// The demo generator prepends the UID mapping from the Construct project.
runOnStartup(runtime => {
    runtime.addEventListener("beforeprojectstart", () => {
        let score = 0;
        const uid = role => biomeDemoUIDs[role];
        const locate = role => runtime.getInstanceByUid(uid(role));
        globalThis.__biomeConstructDemo = () => ({
            layout: runtime.layout.name,
            target: { uid: uid("biome_target"), x: locate("biome_target").x },
            reference: { uid: uid("biome_reference"), x: locate("biome_reference").x },
            tokenPresent: !!locate("biome_token"),
            score,
        });
        runtime.addEventListener("keydown", event => {
            if (event.code !== "Space" || score) return;
            const token = locate("biome_token");
            if (!token) return;
            token.destroy();
            score = 1;
            locate("biome_score").text = "Score: 1  ·  Token collected!";
        });
    });
});
