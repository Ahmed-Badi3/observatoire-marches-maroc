source("01_connexion.R")

sens <- dbGetQuery(con, "SELECT * FROM analytics.obligations_vs_taux_hebdo")

# On enlève la 1re semaine (NA) et on vérifie
sens <- sens |> filter(!is.na(var_taux_10a_pb), !is.na(rendement_hebdo_pct))

sens |> count(categorie)

mlt <- sens |> filter(categorie == "Obligations MLT")

modele <- lm(rendement_hebdo_pct ~ var_taux_10a_pb, data = mlt)
summary(modele)
# Liste des tables/vues de la couche analytics
dbGetQuery(con, "
  SELECT table_name
  FROM information_schema.tables
  WHERE table_schema = 'analytics'
  ORDER BY table_name
")
hebdo <- dbGetQuery(con, "SELECT * FROM analytics.obligations_vs_taux_hebdo")
glimpse(hebdo)
head(hebdo)

sens <- dbGetQuery(con, "SELECT * FROM analytics.sensibilite_fonds_taux")
sens

resultats <- sens |>
  group_by(categorie) |>
  summarise(
    n     = n(),
    pente = coef(lm(rendement_hebdo_pct ~ var_taux_10a_pb))[2],
    r2    = summary(lm(rendement_hebdo_pct ~ var_taux_10a_pb))$r.squared,
    .groups = "drop"
  ) |>
  mutate(effet_100pb_pct = pente * 100)

resultats

library(ggplot2)

p <- ggplot(sens, aes(x = var_taux_10a_pb, y = rendement_hebdo_pct)) +
  geom_point(alpha = 0.5, color = "#2A9DB0") +
  geom_smooth(method = "lm", se = FALSE, color = "#E8836B") +
  facet_wrap(~ categorie, scales = "free_y") +
  labs(
    title    = "Sensibilité des fonds obligataires aux taux",
    subtitle = "Rendement hebdomadaire vs variation hebdomadaire du taux 10 ans",
    x        = "Variation du taux 10 ans (points de base)",
    y        = "Rendement hebdo du fonds (%)",
    caption  = "Sources : AMMC, Bank Al-Maghrib"
  ) +
  theme_minimal()

p
ggsave("figures/sensibilite_taux.png", p, width = 10, height = 4, dpi = 150)

# 1) Identifier la semaine extrême
sens |>
  filter(var_taux_10a_pb > 50) |>
  select(date_semaine, categorie, var_taux_10a_pb, rendement_hebdo_pct)

# 2) Refaire la régression sans elle
sens_sans <- sens |> filter(var_taux_10a_pb < 50)

resultats_sans <- sens_sans |>
  group_by(categorie) |>
  summarise(
    n     = n(),
    pente = coef(lm(rendement_hebdo_pct ~ var_taux_10a_pb))[2],
    r2    = summary(lm(rendement_hebdo_pct ~ var_taux_10a_pb))$r.squared,
    .groups = "drop"
  ) |>
  mutate(effet_100pb_pct = pente * 100)

resultats_sans