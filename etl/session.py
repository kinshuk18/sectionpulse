"""Local Spark session with the project's resource limits."""
from pathlib import Path

from pyspark.sql import SparkSession

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / "data" / "tmp"


def get_spark(app: str, cores: int = 6) -> SparkSession:
    local_dir = TMP / "spark"
    local_dir.mkdir(parents=True, exist_ok=True)
    spark = (
        SparkSession.builder.master(f"local[{cores}]")
        .appName(app)
        .config("spark.driver.memory", "4g")
        .config("spark.local.dir", str(local_dir))
        .config("spark.sql.warehouse.dir", str(TMP / "warehouse"))
        .config("spark.driver.extraJavaOptions", f"-Djava.io.tmpdir={local_dir}")
        .config("spark.sql.shuffle.partitions", "96")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark
