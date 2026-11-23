library(DBI)
library(dplyr)

con <- dbConnect(
  RPostgres::Postgres(),
  dbname   = "observatoire_maroc",
  host     = "localhost",
  port     = 5432,
  user     = "postgres",
  password = Sys.getenv("PG_PASSWORD")
)

dbGetQuery(con, "
  SELECT table_schema, table_name
  FROM information_schema.tables
  WHERE table_schema IN ('staging', 'dw', 'analytics')
  ORDER BY table_schema, table_name
")