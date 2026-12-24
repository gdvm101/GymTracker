export function displayName(person) {
  return person.name.trim() || "Пользователь №" + person.id;
}
