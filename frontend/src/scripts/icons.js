export function iconForConcept(conceptId) {
  return ({
    variables: "box",
    "data-types": "color-palette",
    booleans: "checkmark",
    conditionals: "map",
    loops: "repeat",
    lists: "list",
    functions: "gear",
    events: "alarm"
  })[conceptId] || "brain";
}

export function iconForProject(projectId) {
  return ({
    "pet-mood-meter": "cat",
    "falling-stars": "star",
    "secret-code-maker": "password"
  })[projectId] || "rocket";
}
