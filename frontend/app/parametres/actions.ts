"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { readPreferences, settingsCookie } from "../../lib/user-settings";
import { loadCities, value } from "../../lib/weather";

export async function savePreferences(form: FormData) {
  const temperature = form.get("temperature") === "fahrenheit" ? "fahrenheit" : "celsius";
  const wind = form.get("wind") === "mph" ? "mph" : "kmh";
  const refresh = form.get("refresh") === "manual" ? "manual" : "auto";
  const favorite = form.get("favorite");
  if (typeof favorite !== "string") redirect("/parametres?etat=erreur");
  const current = await readPreferences();
  if (favorite && favorite !== current.favorite) {
    const cities = value(await loadCities());
    if (!cities?.items.some((entry) => entry.location_id === favorite)) redirect("/parametres?etat=erreur");
  }

  const store = await cookies();
  store.set(settingsCookie, [temperature, wind, favorite, refresh].join(","), {
    path: "/", sameSite: "lax", httpOnly: true, maxAge: 365 * 24 * 60 * 60,
  });
  redirect("/parametres?etat=enregistre");
}
