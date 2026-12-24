"""Run a pinned GMA Meituan stack under a private Docker network, with no host mounts."""

import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import tarfile
from tempfile import NamedTemporaryFile
from tempfile import TemporaryDirectory
import time
import urllib.request
import zipfile
import zlib

from .assets import atomic_bytes, get_asset, note, run_command, verify_asset


from .gma_stack import GmaStack, gma_extract, gma_blocks, gma_resources, gma_wait, gma_retag, _stack_local, _stack_docker


_MT_RANGE = (2204048039, 2468663999, 30662655174)
_MT_ARCHIVE = {
    "size": 259352241,
    "sha256": "2f8f0a39f0e33483e7639c14e5a62fb20ed38ee413133d68fd09f591b2f29575",
}
_MT_REV = "a590450a2c0cecac7fd8fa90b2dc7f05842f42db"
_MT_FONT = {
    "url": "https://at.alicdn.com/t/font_407663_9ufqp98dcmw5qaor.ttf",
    "size": 11552,
    "sha256": "b82042b69f1d20e9cb2848f52aab3f23a29c97a7ce99dabb52a58e76dedb0ca7",
}
_MT_LABEL = "org.mobiletaskbridge.gma.meituan"


def _mt_extract(blocks, output):
    gma_extract(blocks, output, _MT_RANGE, 5469427, "meituan-export.zip", _MT_ARCHIVE["size"])


def _mt_blocks():
    return gma_blocks(_MT_RANGE)


def _mt_archive(cache, offline):
    target = cache / "blobs" / _MT_ARCHIVE["sha256"]
    if target.exists():
        return verify_asset(target, _MT_ARCHIVE)
    if offline:
        raise FileNotFoundError("Offline cache miss for GMA Meituan deployment archive")
    note("Reading the locked GMA Meituan archive from Docker Hub (265 MB)")
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as output:
        tmp = Path(output.name)
        try:
            _mt_extract(_mt_blocks(), output)
            output.close()
            verify_asset(tmp, _MT_ARCHIVE)
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)
    return target


_MT_SEEDS = {
    "restaurants": (62472, "d866cc1d779bde080b2ad7a64a4510cb78f03cad1b716d0faacf908bdc337b31"),
    "categories": (15014, "2354b23090a948d1c77aa7156b0d175d6f612d9ed7272de943b230113a5abf34"),
    "foods": (120369, "c3352b1bc1cf3fe7f49a72a9732881e1f64e7887b2c7ad7d96c51d21af659310"),
}
_MT_PICS = "b1432982bf8f4dde5e9344a5c1d6b2798f6a791a97493b77b700e5c106317dcd"


# Locked URLs from the packaged Vue category/profile lists and restaurant discount BSON.
_MT_ICONS = (
    (
        "http://p0.meituan.net/94.0.100/jungle/0ce9a33a4accc536ac9e2d8d91951c924673.png",
        4146,
        "e742718eafd49c07221528d92d67aa1294d9618022c2b20ab77e8941d00c2d95",
    ),
    (
        "http://p0.meituan.net/94.0.100/jungle/6b93ee96be3df7cf2bb6e661280b047d3975.png",
        3498,
        "fecf82fbedfca70ad033757f1757bd0231eb38239a8b7b10df7e18daf9772642",
    ),
    (
        "http://p0.meituan.net/94.0.100/jungle/af6cf63a5dfeb3557bf3099b03002ec34124.png",
        3597,
        "97a93a90fb2077335c5c768c44033375606bfe18a32fff057540ab66254afe77",
    ),
    (
        "http://p0.meituan.net/94.0.100/jungle/deeea00bb23e4fae31ea154678c7a8003838.png",
        3515,
        "43c363827df3f967e2aa0710584a89c236c68cdb0058b0b2f83c6655141a3ccb",
    ),
    (
        "http://p0.meituan.net/94.0.100/jungle/f33ed552c52b4466b6308a2c14dbc62d4882.png",
        4438,
        "6d8a860fcbde378e7041008d6e23a92a71f59317cab156d21110ca9bb87f7edb",
    ),
    (
        "http://p0.meituan.net/94.0.100/jungle/f5ef975cae40ecc1a21dae61f44575d59129.png",
        8121,
        "89cbca29d0dfb27fbb1d7d863bf4b62871fffb44cd5360a5744fbcaccb213857",
    ),
    (
        "http://p0.meituan.net/xianfu/019d1bbb1310b1531e6af6172c9a5095581.png",
        664,
        "00ff3e5e7ab6b194c0db17d2cd94cf391bef8a483f981ec0269b108ccc31fee0",
    ),
    (
        "http://p0.meituan.net/xianfu/f8bc8dffdbc805878aa3801a33f563cd1001.png",
        1036,
        "631472323dcf9b274eae1b6b90c0d481c7836ba22995ffb2fa5c0d29af77c2e7",
    ),
    (
        "http://p1.meituan.net/94.0.100/jungle/0e63b86b4ff14d214c1999a979fd21d14273.png",
        3765,
        "ca2093fcab76d29844ab5215b4e5312f87d2f559ff934c828fd5b6ee7a6e978a",
    ),
    (
        "http://p1.meituan.net/94.0.100/jungle/1543bbcb048218424e2420a6934e17b24236.png",
        3832,
        "6947a989c4f098e87b77aa435b9ba97bb401fde37e82cec30fc817bfffeef413",
    ),
    (
        "http://p1.meituan.net/94.0.100/jungle/b40b7d72233f7a76dd9d97af40b4b8975414.png",
        4932,
        "333e499c19d0895bbc9655049988a65bfdc7b6b9f9f38babfd7c8263967113e7",
    ),
    (
        "http://p1.meituan.net/94.0.100/jungle/b6033c2f9aa26cdf37ea24fb1346d2dc4690.png",
        4274,
        "02aa8e0d339421dfdbdad541aeb44079054877de0b75ec2fb75c3c345dda23b0",
    ),
    (
        "http://p1.meituan.net/jungle/bd3ea637aeaa2fb6120b6938b5e468a13442.png",
        3130,
        "d8a60185d11c6f5ec01b286f2369d5143135a96f49714b92c501bd8d00d6be3f",
    ),
    (
        "http://p1.meituan.net/xianfu/9c997ecce6150671b8459738a26f8bd9767.png",
        825,
        "d9137ca32f5131d170d00b1c580f9f0efb15d74cc4a88aed9109d21302216fd6",
    ),
    (
        "http://p0.meituan.net/50.0.100/xianfu/55454d4faaed6ad212b2b8a929edef372425.jpg",
        1769,
        "ae852e99a0a750c6deeb2e82067f945b3473a7747303a3008f834039959090b7",
    ),
    (
        "http://p0.meituan.net/50.0.100/xianfu/5d02f44df0f9f26ea0eca95957824bae4444.jpg",
        3465,
        "cee517ef7298945e69ab458046d0863642d259ae3ca9e91dedce87fa94e83692",
    ),
    (
        "http://p0.meituan.net/50.0.100/xianfu/7b3e3fb4fc9b45dcda74d7e916f025ea2878.jpg",
        2171,
        "4e20baacfeea541125885fd823577ca305383f2b66b1c95d176fb3b3d8630353",
    ),
    (
        "http://p0.meituan.net/50.0.100/xianfu/875f13a76045b7f6862a2b7149babec32329.jpg",
        1648,
        "b315f8100c5d8ceb9fb36c9c0038c54bc6a90a798e0c8a1a01885f5a7cde0162",
    ),
    (
        "http://p0.meituan.net/50.0.100/xianfu/a813bff1813024b05ff45422deac24bd4276.jpg",
        3437,
        "2a05b2280bd4daff3e9cbfac872308001dd6f8426f0337f9314782c800eb321d",
    ),
    (
        "http://p0.meituan.net/50.0.100/xianfu/cf5ddfcae114ed8d7d147d51064532252477.jpg",
        1725,
        "ced90f2ed9329bfd6f25f826cedc32dea29d19d330c5d968237e62bfc5db2dba",
    ),
    (
        "http://p1.meituan.net/50.0.100/xianfu/2c14b3425c7bf1f3d63d11f47a7ef9ea2230.jpg",
        1539,
        "e4217b3bd70f31dea9d18d6e75230e2d3dc9a0105a8e7ebecfc16c3204cb2d8c",
    ),
    (
        "http://p1.meituan.net/50.0.100/xianfu/317aabdd31dfcfa1739149089a2e041a2780.jpg",
        2097,
        "913f017095d550d116cf3540674d754fa26812ffb5df34fc704af590b42f1d44",
    ),
    (
        "http://p1.meituan.net/50.0.100/xianfu/55748d5fa531a057258f68d029fe20542466.jpg",
        1768,
        "453f386ab5da359ed8531b913d057cc04aadb94fc8d5601a3a10fb85d84ec2eb",
    ),
    (
        "http://p1.meituan.net/50.0.100/xianfu/7ad7da19bfadd5e6081b7606025214254582.jpg",
        3668,
        "6f148c3fb49954a11597e6db1c9376bcb682a672e986a04623722ea998668111",
    ),
    (
        "http://p1.meituan.net/50.0.100/xianfu/9c1388ba5fbb367c1a93996f39c2fba94506.jpg",
        3798,
        "997e7c6fc7da9b055ce1706cb40058c8a97e743c822a20d165e362f0af0efe26",
    ),
    (
        "http://p1.meituan.net/50.0.100/xianfu/a361ce97f9f00f2715bb960a789d925e2315.jpg",
        1696,
        "492b18980101c806a8bae288388e1d1a3ef4b2fb1e61f0b3a6638dc0701aa6e5",
    ),
    (
        "http://p1.meituan.net/50.0.100/xianfu/bbae84a587711ac12badb9453406ad694851.jpg",
        3857,
        "9d0d8773cb24430b8da8734f2b607c8072429ef4464da344c2fe4416c3478699",
    ),
)


def _mt_pictures(stream, names):
    # Stream the pinned source tree, stop after the last referenced picture.
    # Never extract tar paths, links or unreferenced content to the filesystem.
    files = {}
    prefix = "GMA-" + _MT_REV + "/src/gma/apps/seed_data/mall_meituan/images/meituan/"
    with tarfile.open(fileobj=stream, mode="r|gz") as tree:
        for member in tree:
            if member.offset > 350_000_000:
                raise ValueError("Unexpected GMA source tree layout")
            if not member.name.startswith(prefix):
                continue
            name = member.name[len(prefix) :]
            if name not in names:
                continue
            if not member.isfile() or member.size > 4_000_000 or name in files:
                raise ValueError("Invalid GMA picture")
            files[name] = tree.extractfile(member).read()
            if len(files) == len(names):
                break
    _mt_check_pics(files)
    return files


def _mt_check_pics(files):
    hashes = b"".join(hashlib.sha256(files[name]).digest() for name in sorted(files))
    if len(files) != 194 or hashlib.sha256(hashes).hexdigest() != _MT_PICS:
        raise ValueError("GMA image set failed verification")


def prepare_meituan(cache, offline=False):
    """Resolve locked inputs without calling Docker."""
    archive = _mt_archive(cache, offline)
    seeds = {}
    names = set()
    for name, (size, sha) in _MT_SEEDS.items():
        url = (
            f"https://raw.githubusercontent.com/Tongyi-Zhiwen/GMA/{_MT_REV}/"
            f"src/gma/apps/seed_data/mall_meituan/meituan_{name}.json"
        )
        path = get_asset({"url": url, "size": size, "sha256": sha}, cache, offline)
        seeds[name] = json.loads(path.read_bytes())
        names.update(
            re.findall(
                r'"/gma-cached-assets/meituan/([A-Za-z0-9_-]+\.(?:jpg|png|webp|jpeg))"',
                path.read_text(encoding="utf8"),
            )
        )
    if len(names) != 194:
        raise ValueError("Unexpected GMA picture names")
    pictures = cache / "gma-meituan" / _MT_PICS
    if all((pictures / name).is_file() for name in names):
        files = {name: (pictures / name).read_bytes() for name in names}
        _mt_check_pics(files)
    elif offline:
        raise FileNotFoundError("Offline cache miss for GMA Meituan images")
    else:
        note("Fetching the 194 locked GMA Meituan pictures")
        with urllib.request.urlopen(
            "https://codeload.github.com/Tongyi-Zhiwen/GMA/tar.gz/" + _MT_REV, timeout=120
        ) as response:
            files = _mt_pictures(response, names)
        for name, data in files.items():
            atomic_bytes(pictures / name, data)
    import concurrent.futures

    def fetch_icon(item):
        url, size, sha = item
        meta = {"url": url.replace("http://", "https://"), "size": size, "sha256": sha}
        return url, get_asset(meta, cache, offline).read_bytes()

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        icons = dict(pool.map(fetch_icon, _MT_ICONS))
    return archive, seeds, files, get_asset(_MT_FONT, cache, offline), icons


_mt_docker = _stack_docker
_mt_local = _stack_local


def meituan_preflight():
    """Reject remote Docker contexts before making any Android changes."""
    _mt_local()


def _mt_record(directory):
    path = directory / "meituan.json"
    if not path.exists():
        return None
    record = json.loads(path.read_bytes())
    if not all(re.fullmatch("[0-9a-f]{32}", str(record.get(field))) for field in ("owner", "epoch")):
        raise RuntimeError("Invalid Meituan ownership record")
    if "port" in record and (type(record["port"]) is not int or not 0 < record["port"] < 65536):
        raise RuntimeError("Invalid recorded Meituan port")
    return record


def _mt_resources(record):
    return gma_resources(record, ("mongo", "backend", "frontend"), _MT_LABEL, _mt_docker)


def stop_meituan(directory, expected_run=None):
    record = _mt_record(directory)
    if record and (expected_run is None or expected_run == record["epoch"]):
        _mt_local()
        containers, network = _mt_resources(record)
        if containers:
            _mt_docker("container", "rm", "--force", "--volumes", *containers.values())
        if network:
            _mt_docker("network", "rm", *network)
        if _mt_record(directory) == record:
            (directory / "meituan.json").unlink()


def _mt_endpoint(container):
    (row,) = _mt_docker("port", container, "80/tcp").splitlines()
    match = re.fullmatch(r"127\.0\.0\.1:(\d+)", row)
    if not match:
        raise RuntimeError("Meituan must listen only on IPv4 loopback")
    return int(match.group(1))


def meituan_port(directory):
    """Preserve the ADB mapping for recovery even if containers were removed manually."""
    record = _mt_record(directory)
    if not record:
        return None
    _mt_local()
    containers, _ = _mt_resources(record)
    saved = record.get("port")
    frontend = containers.get("frontend")
    if (
        not frontend
        or _mt_docker("inspect", "--type", "container", "--format", "{{.State.Running}}", frontend) != "true"
    ):
        return saved
    port = _mt_endpoint(frontend)
    if saved is not None and port != saved:
        raise RuntimeError("The active Meituan port differs from the episode record")
    return port


_mt_wait = gma_wait


def _mt_mongo(container, expression):
    return _mt_docker("exec", container, "mongo", "--quiet", "takeaway", "--eval", expression, timeout=20)


def _mt_read(container):
    result = _mt_mongo(
        container,
        """
assert(db.mtb_cart.findOne({_id:9901}));
assert.eq(db.getCollectionInfos({name:"shoppingcarts",type:"view"}).length,1);
var user = db.admins.findOne({id:9901,username:'owner',status:1});
print(JSON.stringify({
  user_id: user && user.id,
  restaurants: db.restaurants.count(),
  categories: db.categories.count(),
  foods: db.foods.count(),
  cart: db.shoppingcarts.find({user_id:9901}, {_id:0,restaurant_id:1,sku_id:1,name:1,num:1,price:1,user_id:1})
             .sort({restaurant_id:1, sku_id:1}).toArray(),
  orders: db.orders.count({user_id:9901})
}));
""",
    )
    obj = json.loads(result)
    if obj.get("user_id") != 9901 or [obj[k] for k in ("restaurants", "categories", "foods")] != [
        70,
        104,
        229,
    ]:
        raise RuntimeError("GMA Meituan owner or seed data missing")
    return obj


def meituan_state(directory):
    record = _mt_record(directory)
    if not record:
        raise RuntimeError("No GMA Meituan episode, run setup first.")
    _mt_local()
    containers, network = _mt_resources(record)
    if not network or len(containers) != 3:
        raise RuntimeError("Meituan service is incomplete")
    statuses = _mt_docker(
        "inspect", "--type", "container", "--format", "{{.State.Running}}", *containers.values()
    )
    if statuses.splitlines() != ["true"] * 3:
        raise RuntimeError("A Meituan container is not running")
    return {"epoch": record["epoch"], **_mt_read(containers["mongo"])}


_MT_IMAGES = {
    "mongo4": (
        "52c42cbab240b3c5b1748582cc13ef46d521ddacae002bbbda645cebed270ec0",
        "d896c071ac6936bcb205f35c17a556b9cabf54733c4e1f4d68cda1348424d65d",
    ),
    "backend": (
        "f1312f6aaddb57f4e01210872c05c10ab1ace390968cc701ad4ec37aae0e9281",
        "1cf72f8022cbf4584ffe5435f057021d3c93d238217c915216042d03191bd7fc",
    ),
    "frontend": (
        "8b7b209f2261934367b6717a0cbc56a839c656f3869e2de0425667e7f92ea790",
        "93d7961d7dedaf0cd1406a7e5a1582923059c01257a69f29e4b776de663900ab",
    ),
}


_mt_retag = gma_retag


def _mt_load(archive, component, root):
    index, config = _MT_IMAGES[component]
    tag = "mtb/gma-meituan:" + component + "-" + index[:20]
    lookup = ("image", "inspect", "--format", "{{.Id}}", tag)
    image = _mt_docker(*lookup, check=False)
    if not image:
        dest = root / (component + ".tar")
        with archive.open("meituan/docker-images/" + component + ".tar.gz") as stream:
            _mt_retag(stream, dest, tag)
        if not _mt_docker(*lookup, check=False):
            _mt_docker("image", "load", "--input", dest, timeout=240)
        dest.unlink()
        image = _mt_docker(*lookup)
    if image not in ("sha256:" + index, "sha256:" + config):
        raise RuntimeError("Unexpected Docker image for " + tag)
    return image


def _mt_create(directory, run, archive, root):
    _mt_local()
    with zipfile.ZipFile(archive) as z:
        images = {key: _mt_load(z, key, root) for key in _MT_IMAGES}
    stack = GmaStack("meituan", directory, root)
    try:
        stack.begin(run)
        mongo = stack.create("mongo", images["mongo4"])
        backend = stack.create(
            "backend", images["backend"], "--env", "MONGO_DB_URL=mongodb://meituan-mongo:27017/takeaway",
            "--env", "MONGO_SESSION_URL=mongodb://meituan-mongo:27017/session"
        )
        frontend = stack.create("frontend", images["frontend"], port=80)
        stack.start("mongo")
        _mt_wait(lambda: _mt_mongo(mongo, "print(db.runCommand({ping:1}).ok)") == "1", "MongoDB")
        return mongo, backend, frontend
    except BaseException:
        stop_meituan(directory, run)
        raise


# The original site only persists Vuex changes in Web Storage. Keep a single atomic
# Mongo snapshot per owner and project its rows through the GMA shoppingcarts view.
_MT_INIT = """
var data = JSON.parse(cat('/tmp/mtb.json'),function(key,value){
    if(value && typeof value === 'object' && value.$date) return new Date(value.$date);
    return value;
});
['restaurants','categories','foods'].forEach(function(k) {db[k].insertMany(data[k]);});
db.categories.find().forEach(function(category){
    var ids = db.foods.find({restaurant_id:category.restaurant_id, category_id:category.id})
                      .map(function(row){return row._id;});
    db.categories.updateOne({_id:category._id},{$set:{spus:ids}});
});
db.admins.insertOne({id:9901,username:'owner',password:'DIjVZpTC+zvMQW4SLBBy6w==',status:1,
                     address:[],city:'',avatar:'/img/delivery-avatar.61d561c7.png',create_time:new Date(0)});
function maxId(name){return Math.max.apply(null, data[name].map(function(row){return row.id;}));}
db.ids.insertOne({restaurant_id:maxId('restaurants'),food_id:maxId('foods'),category_id:maxId('categories'),
                  user_id:9901,address_id:0,order_id:0,sku_id:maxId('foods'),shopping_cart_id:0,comment_id:0});
db.mtb_cart.insertOne({_id:9901,rows:[]});
assert.commandWorked(db.createView('shoppingcarts','mtb_cart',[
    {$unwind:'$rows'},{$replaceRoot:{newRoot:'$rows'}}
]));
"""

_MT_ROUTES = """
const cartStore = () => mongoose.connection.collection('mtb_cart');
router.get('/gma_cart', async (req,res) => {
  if (req.session.user_id !== 9901) return res.sendStatus(403);
  try {
    const doc = await cartStore().findOne({_id:9901});
    const data = {};
    for (const row of doc.rows) {
      const r = String(row.restaurant_id);
      if (!data[r]) data[r] = {totalPrice:0,totalNum:0,restaurant_name:row.restaurant_name,pic_url:row.pic_url};
      const restaurant = data[r];
      restaurant[row.sku_id] = {name:row.name,price:row.price,foods_pic:row.foods_pic,num:row.num,id:row.sku_id};
      restaurant.totalPrice = Number((restaurant.totalPrice + row.price*row.num).toFixed(2));
      restaurant.totalNum += row.num;
    }
    res.send({status:200,data});
  } catch(e) {res.sendStatus(500);}
});
router.post('/mtb_cart', async (req,res) => {
  if(req.session.user_id !== 9901) return res.sendStatus(403);
  try {
    const rows = [];
    for(const rid of Object.keys(req.body)) {
      if(!/^[1-9][0-9]*$/.test(rid)) return res.sendStatus(400);
      const restaurant_id = Number(rid);
      const shop = await mongoose.connection.collection('restaurants').findOne({id:restaurant_id});
      if(!shop) return res.sendStatus(400);
      for(const key of Object.keys(req.body[rid])) {
        if(!/^[1-9][0-9]*$/.test(key)) continue;
        const sku_id = Number(key), num = req.body[rid][key].num;
        if(!Number.isSafeInteger(num)||num<1) return res.sendStatus(400);
        const item = await mongoose.connection.collection('foods').findOne({restaurant_id,'skus.id':sku_id});
        if(!item) return res.sendStatus(400);
        const price = Number(item.skus.find(sku => sku.id===sku_id).price);
        rows.push({user_id:9901,restaurant_id,sku_id,num,price,name:item.name,
                   restaurant_name:shop.name,pic_url:shop.pic_url,foods_pic:item.pic_url});
      }
    }
    await cartStore().updateOne({_id:9901},{$set:{rows}});
    res.send({status:200});
  } catch(e) {res.sendStatus(500);}
});
"""

_MT_BOOT = """<script>
(function(){
  function fit(){document.documentElement.style.fontSize=Math.min(document.documentElement.clientWidth||375,540)/10+'px';}
  fit();window.addEventListener('resize',fit);
  function exchange(path,body){
    var xhr=new XMLHttpRequest();
    xhr.open(body?'POST':'GET','/api/'+path,false);
    xhr.setRequestHeader('Content-Type','application/json');
    xhr.send(body||null);
    if(xhr.status!==200) throw Error('Meituan host unavailable');
    const value=JSON.parse(xhr.responseText);
    if(value.status!==200) throw Error('Meituan session unavailable');
    return value.data;
  }
  exchange('admin/user_login',JSON.stringify({username:'owner',password:'123456'}));
  localStorage.setItem('mt-username','owner');
  localStorage.setItem('cartList',JSON.stringify(exchange('v1/gma_cart')));
  const set=Storage.prototype.setItem;
  Storage.prototype.setItem=function(k,v){
    if(this===localStorage && k==='cartList' && this.getItem(k)!==v) exchange('v1/mtb_cart',v);
    return set.call(this,k,v);
  };
})();
</script>"""


def _mt_seed(root, mongo, seeds):
    for name, data in [("mtb.json", json.dumps(seeds)), ("mtb.js", _MT_INIT)]:
        path = root / name
        path.write_text(data, encoding="utf8")
        _mt_docker("cp", path, mongo + ":/tmp/" + name)
    _mt_docker("exec", mongo, "mongo", "--quiet", "takeaway", "/tmp/mtb.js")
    result = _mt_read(mongo)
    if result["orders"] or result["cart"]:
        raise RuntimeError("Unexpected orders or cart on a new Meituan instance")


def _mt_patch(root, backend, frontend, pictures, font, icons):
    for name in ("routes/v1.js", "controller/v1/restaurant.js"):
        path = root / Path(name).name
        remote = backend + ":/app/" + name
        _mt_docker("cp", remote, path)
        text = path.read_text(encoding="utf8")
        if name == "routes/v1.js":
            if "export default router;" not in text:
                raise ValueError("Unknown Meituan backend routes")
            text = "import mongoose from 'mongoose';\n" + text.replace(
                "export default router;", _MT_ROUTES + "\nexport default router;"
            )
        else:
            # With an isolated network the upstream Amap fetch throws before its own
            # fallback can run. Select that exact no-route branch deterministically.
            start = text.index("      let result = null;", text.index("async getDistance("))
            end = text.index("      if (result.status !== '1') {        // On request error", start)
            text = text[:start] + "      const result = {status:'0'};\n" + text[end:]
            text = text.replace(
                "RestaurantModel.find({}).limit(",
                "RestaurantModel.find(req.query.third_category ? {third_category:String(req.query.third_category)} : {}).limit(",
            )
        path.write_text(text, encoding="utf8")
        _mt_docker("cp", path, remote)
    site = root / "html"
    remote = frontend + ":/usr/share/nginx/html"
    _mt_docker("cp", remote, site)
    index = site / "index.html"
    text = index.read_text(encoding="utf8")
    script = "<script src=http://g.tbcdn.cn/mtb/lib-flexible/0.3.4/??flexible_css.js,flexible.js></script>"
    if script not in text:
        raise ValueError("Unknown Meituan frontend")
    index.write_text(text.replace(script, _MT_BOOT), encoding="utf8")
    folder = site / "gma-cached-assets" / "meituan"
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in pictures.items():
        (folder / name).write_bytes(data)
    (folder.parent / "icon.ttf").write_bytes(font.read_bytes())
    replacements = {}
    for url, data in icons.items():
        # Match the upstream GMA cached filename convention used by discounts2.
        name = hashlib.sha1(url.encode(), usedforsecurity=False).hexdigest()[:16] + Path(url).suffix
        (folder.parent / name).write_bytes(data)
        replacements[url] = "/gma-cached-assets/" + name
    for css in (site / "css").glob("*.css"):
        text = css.read_text(encoding="utf8")
        text = re.sub(
            r"url\((?:https?:)?//at\.alicdn\.com/t/font_407663_9ufqp98dcmw5qaor\.[^)]+\)",
            "url(/gma-cached-assets/icon.ttf)",
            text,
        )
        css.write_text(text, encoding="utf8")
    for js in (site / "js").glob("*.js"):
        original = text = js.read_text(encoding="utf8")
        for url, local in replacements.items():
            text = text.replace(url, local)
        if "nearby-shops" in text:
            text = text.replace(
                "sort_type:this.sortType}",
                'sort_type:this.sortType,third_category:(new URLSearchParams(location.hash.split("?")[1])).get("type")||""}',
            )
        if text != original:
            js.write_text(text, encoding="utf8")
    _mt_docker("cp", str(site) + "/.", remote + "/")


def _mt_alive(port):
    from http.cookiejar import CookieJar

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(CookieJar())
    )
    url = "http://127.0.0.1:" + str(port)
    with opener.open(url + "/meituan/", timeout=4) as response:
        if b"mtb_cart" not in response.read(30000):
            return False
    login = urllib.request.Request(
        url + "/api/admin/user_login",
        data=b'{"username":"owner","password":"123456"}',
        headers={"Content-Type": "application/json"},
    )
    with opener.open(login, timeout=4) as response:
        if json.load(response).get("username") != "owner":
            return False
    with opener.open(url + "/api/v1/gma_cart", timeout=4) as response:
        if json.load(response) != {"status": 200, "data": {}}:
            return False
    with opener.open(url + "/api/v1/restaurants?lng=113&lat=23&limit=70", timeout=5) as response:
        return len(json.load(response).get("data", [])) == 70


def start_meituan(cache, directory, run):
    archive, seeds, pictures, font, icons = prepare_meituan(cache, True)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        mongo, backend, frontend = _mt_create(directory, run, archive, root)
        try:
            _mt_seed(root, mongo, seeds)
            _mt_patch(root, backend, frontend, pictures, font, icons)
            _mt_docker("start", backend, frontend)
            port = _mt_endpoint(frontend)
            record = _mt_record(directory)
            if not record or record["epoch"] != run:
                raise RuntimeError("Meituan ownership changed during startup")
            ids, networks = _mt_resources(record)
            if ids != {"mongo": mongo, "frontend": frontend, "backend": backend} or len(networks) != 2:
                raise RuntimeError("Meituan service changed before commit")
            atomic_bytes(directory / "meituan.json", json.dumps({**record, "port": port, "ids": ids, "networks": networks}).encode())
            _mt_wait(lambda: _mt_alive(port), "login and menu")
            return port
        except BaseException:
            stop_meituan(directory, run)
            raise
