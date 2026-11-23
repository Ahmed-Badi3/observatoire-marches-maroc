source("01_connexion.R")   # réutilise la connexion du premier script

masi <- dbGetQuery(con, "SELECT * FROM dw.v_indices_quotidien")

glimpse(masi)   # montre les colonnes et leur type
head(masi)      # montre les 6 premières lignes
library(ggplot2)

unique(masi$indice)   # affiche les noms exacts des indices

p <- ggplot(masi, aes(x = date, y = base_100, color = indice)) +
  geom_hline(yintercept = 100, linetype = "dashed", color = "grey60") +
  geom_line(linewidth = 0.7) +
  scale_color_manual(values = c("MASI" = "#E8836B", "MASI 20" = "#2A9DB0")) +
  labs(
    title    = "MASI et MASI 20 en base 100",
    subtitle = "Base 100 au 01/11/2023 · hors dividendes",
    x        = NULL,
    y        = "Base 100",
    color    = NULL,
    caption  = "Source : Bourse de Casablanca"
  ) +
  theme_minimal() +
  theme(legend.position = "top")

p   # affiche le graphique

dir.create("figures", showWarnings = FALSE)
ggsave("figures/masi_base100.png", p, width = 9, height = 5, dpi = 150, bg = "white")