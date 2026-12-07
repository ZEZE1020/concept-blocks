import { defineCollection } from "astro:content";
import { glob } from "astro/loaders";
import { z } from "astro/zod";

const lessons = defineCollection({
  loader: glob({ base: "./src/content/lessons", pattern: "**/*.md" }),
  schema: z.object({
    conceptId: z.string(),
    title: z.string(),
    ageBand: z.string(),
    summary: z.string(),
    analogy: z.string(),
    steps: z.array(z.string()),
    practicePrompt: z.string()
  })
});

export const collections = { lessons };
