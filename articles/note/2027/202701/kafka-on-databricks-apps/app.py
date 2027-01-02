import os, io, time, json, tempfile, subprocess, uuid, zipfile, hashlib, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from jdk4py import JAVA
from confluent_kafka import Producer, Consumer, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic

work=Path(tempfile.mkdtemp())
cfg={"bootstrap.servers":"127.0.0.1:19092","socket.timeout.ms":10000}
topic="lab-events"
state={"status":"starting"}
lock=threading.Lock()
tests=[]

def probe(value):
    with lock:
        if proc.poll() is not None: raise RuntimeError("Broker exited")
        key=uuid.uuid4().hex
        sent=[]
        producer.produce(topic,key=key,value=value,on_delivery=lambda err,m:sent.append((err,m)))
        producer.flush(12)
        if not sent or sent[0][0]: raise RuntimeError("No delivery confirmation")
        record=sent[0][1]
        consumer=Consumer({**cfg,'group.id':'lab-'+key,'enable.auto.commit':False})
        try:
            consumer.assign([TopicPartition(topic,record.partition(),record.offset())])
            msg=consumer.poll(12)
            if msg is None or msg.error(): raise RuntimeError("Consumer failed")
            if (msg.key(),msg.value(),msg.offset())!=(key.encode(),value.encode(),record.offset()):
                raise RuntimeError("Mismatch")
            return dict(status="passed",topic=msg.topic(),partition=msg.partition(),offset=msg.offset(),
                        key=key,value=msg.value().decode(),kafka="4.2.2")
        finally:
            consumer.close()

def boot():
    global proc,producer,state
    data=b''.join(p.read_bytes() for p in sorted(Path('.').glob('broker-*.part')))
    if hashlib.sha256(data).hexdigest()!=Path('broker.sha256').read_text().strip():
        raise ValueError("Missing broker libraries")
    zipfile.ZipFile(io.BytesIO(data)).extractall(work)
    props=work/'server.properties'
    props.write_text(f"""process.roles=broker,controller
node.id=1
controller.quorum.bootstrap.servers=127.0.0.1:19093
listeners=PLAINTEXT://127.0.0.1:19092,CONTROLLER://127.0.0.1:19093
advertised.listeners=PLAINTEXT://127.0.0.1:19092
controller.listener.names=CONTROLLER
listener.security.protocol.map=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
inter.broker.listener.name=PLAINTEXT
log.dirs={work}/data
log.retention.hours=1
log.segment.bytes=16777216
offsets.topic.replication.factor=1
transaction.state.log.replication.factor=1
transaction.state.log.min.isr=1
share.coordinator.state.topic.replication.factor=1
share.coordinator.state.topic.min.isr=1
auto.create.topics.enable=false
""")
    java=[str(JAVA),'-Xmx512m','-XX:ActiveProcessorCount=2','-cp',str(work/'*')]
    storage=java+['kafka.tools.StorageTool']
    cid=subprocess.check_output(storage+['random-uuid'],text=True).strip().splitlines()[-1]
    subprocess.run(storage+['format','--standalone','-t',cid,'-c',str(props)],check=True)
    proc=subprocess.Popen(java+['kafka.Kafka',str(props)])
    for _ in range(90):
        if proc.poll() is not None: raise RuntimeError("Broker startup failed")
        import socket
        try:
            with socket.create_connection(('127.0.0.1',19092),1): break
        except OSError: time.sleep(1)
    else: raise TimeoutError("Kafka listener did not start")
    admin=AdminClient(cfg)
    admin.list_topics(timeout=20)
    admin.create_topics([NewTopic(topic,num_partitions=1,replication_factor=1)],request_timeout=20)[topic].result()
    producer=Producer({**cfg,'message.timeout.ms':10000,'acks':'all'})
    for v in ['hello-kafka','こんにちは Kafka','{"id":3}']:
        state=probe(v)
        tests.append(state)
        print('LAB_RESULT',json.dumps(state,ensure_ascii=False),flush=True)

class Handler(BaseHTTPRequestHandler):
    def send(self,obj,code=200):
        self.send_response(code)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(json.dumps(obj,ensure_ascii=False).encode())
    def do_GET(self):
        if self.path=='/api/status':
            return self.send({"status":"passed","tests":tests} if proc.poll() is None else {"status":"offline"})
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(Path('index.html').read_bytes())
    def do_POST(self):
        if self.path!='/api/test' or self.headers.get_content_type()!='application/json':return self.send({},400)
        if state['status']!='passed':return self.send(state,503)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4096:raise ValueError()
            v=json.loads(self.rfile.read(n))['value']
            if not isinstance(v,str) or not v:raise ValueError()
            self.send(probe(v))
        except (ValueError,KeyError,TypeError):self.send({},400)
        except Exception:self.send({'status':'failed'},503)

if __name__=='__main__':
    boot()
    if [t["offset"] for t in tests] != [0,1,2] or proc.poll() is not None: raise RuntimeError("Startup test failed")
    ThreadingHTTPServer(('0.0.0.0',int(os.getenv('DATABRICKS_APP_PORT','8017'))),Handler).serve_forever()
