// Read-only probe: build AmazonS3 from env exactly as from_env() does, then
// GET a missing key inside the role's prefix (expect NotFound = signed and
// allowed), GET a missing key outside it (expect 403), and try a LIST.
use object_store::{aws::AmazonS3Builder, path::Path, ObjectStore, ObjectStoreExt, Error};
use futures::TryStreamExt;

#[tokio::main]
async fn main() {
    let inside = std::env::var("PROBE_INSIDE").unwrap();
    let outside = std::env::var("PROBE_OUTSIDE").unwrap();
    let list_prefix = std::env::var("PROBE_LIST").unwrap();
    let s3 = AmazonS3Builder::from_env().build().expect("build");
    let mut ok = true;

    match s3.get(&Path::from(inside.as_str())).await {
        Err(Error::NotFound { .. }) => println!("PASS get inside prefix: NotFound (STS creds accepted)"),
        Ok(_) => println!("PASS get inside prefix: object exists and was read"),
        Err(e) => { ok = false; println!("FAIL get inside prefix: {e}") }
    }
    match s3.get(&Path::from(outside.as_str())).await {
        Err(e) => println!("INFO get outside prefix: {e}"),
        Ok(_) => { ok = false; println!("FAIL get outside prefix succeeded") }
    }
    let r: Result<Vec<_>, _> = s3.list(Some(&Path::from(list_prefix.as_str()))).try_collect().await;
    match r {
        Ok(v) => println!("INFO list {list_prefix}: {} objects", v.len()),
        Err(e) => println!("INFO list {list_prefix}: {e}"),
    }
    std::process::exit(if ok { 0 } else { 1 });
}
