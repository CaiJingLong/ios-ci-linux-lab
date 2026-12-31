#!/usr/bin/env python3
"""Validate the selected *physical paired iPhone* against a local dev profile.
No network, no signing material output except requested local entitlements."""
import argparse,datetime,json,pathlib,plistlib,sys,re
def fail(message):
    raise ValueError(message)
def fields(obj,key):
    # Xcode 26 uses hardwareProperties/deviceProperties/connectionProperties.
    # Xcode 27 JSON v5 also exposes a properties dictionary; inspect only the
    # selected device's returned property tree, exact terminal field names.
    result=[]
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k.lower().split(".")[-1]==key.lower() and isinstance(v,str):
                result.append(v)
            elif isinstance(v,dict):
                result.extend(fields(v,key))
    return result
def one_value(obj,key):
    vals=fields(obj,key)
    distinct={v.casefold() for v in vals}
    if len(distinct)!=1: fail("Selected device lacks unambiguous "+key+"; inspect devicectl details/Device Hub")
    return vals[0]
def validate_device(data):
    info=data.get("info",{})
    if info.get("outcome") not in (None,"success"): fail("devicectl query did not succeed")
    result=data.get("result")
    if not isinstance(result,dict) or "devices" in result: fail("Expected details for exactly one selected device, not a device list")
    # The selected device info only; never infer hardware UDID from CoreDevice identifier.
    udid=one_value(result,"udid")
    if not re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{8}-[0-9a-fA-F]{16}",udid): fail("Selected device hardware UDID has unexpected format")
    if one_value(result,"reality").casefold()!="physical": fail("Selected device is not physical")
    if one_value(result,"platform").casefold()!="ios": fail("Selected device is not iOS")
    if one_value(result,"productType").casefold().startswith("iphone")==False: fail("Selected device is not an iPhone")
    if one_value(result,"pairingState").casefold()!="paired": fail("Selected iPhone is not paired")
    return udid
def validate_profile(profile,udid,bundle,now=None):
    now=now or datetime.datetime.now(datetime.timezone.utc)
    exp=profile.get("ExpirationDate")
    if not isinstance(exp,datetime.datetime): fail("Invalid profile expiry")
    if exp.tzinfo is None: exp=exp.replace(tzinfo=datetime.timezone.utc)
    if exp<=now: fail("Profile expired")
    devices=profile.get("ProvisionedDevices",[])
    if not isinstance(devices,list) or udid.casefold() not in {str(x).casefold() for x in devices}:
        fail("Development profile does NOT cover the selected paired iPhone hardware UDID "+udid)
    if not re.fullmatch(r"[A-Za-z0-9.-]+",bundle) or "." not in bundle: fail("Invalid registered bundle identifier")
    ent=profile.get("Entitlements",{})
    if ent.get("get-task-allow") is not True: fail("Use a development profile, not distribution")
    pattern=ent.get("application-identifier","")
    team=ent.get("com.apple.developer.team-identifier","")
    if "." not in pattern or not team: fail("Profile lacks app/team identifier")
    prefix=pattern.split(".",1)[0]
    actual=prefix+"."+bundle
    if not (actual==pattern or (pattern.endswith(".*") and actual.startswith(pattern[:-1]))): fail("Bundle ID is not covered")
    return {"application-identifier":actual,"com.apple.developer.team-identifier":team,"get-task-allow":True}
def self_test():
    udid="00008030-1234567890ABCDEF"; other="00008030-0000000000000001"
    old={"info":{"outcome":"success"},"result":{"identifier":"core-device-id","hardwareProperties":{"udid":udid,"reality":"physical","platform":"iOS","productType":"iPhone17,3"},"connectionProperties":{"pairingState":"paired"}}}
    new={"info":{"outcome":"success"},"result":{"identifier":"different-core-device-id","properties":{"hardware":{"udid":udid,"reality":"physical","platform":"iOS","productType":"iPhone17,3"},"state":{"pairingState":"paired"}}}}
    prof={"ExpirationDate":datetime.datetime(2099,1,1),"ProvisionedDevices":[other,udid.lower()],"Entitlements":{"get-task-allow":True,"application-identifier":"DEMO.*","com.apple.developer.team-identifier":"DEMO"}}
    assert validate_device(old)==udid
    assert validate_device(new)==udid
    assert validate_profile(prof,udid,"com.example.test")["application-identifier"]=="DEMO.com.example.test"
    def reject(fn):
        try:fn()
        except ValueError:return
        raise AssertionError("expected rejection")
    reject(lambda:validate_profile({**prof,"ProvisionedDevices":[other]},udid,"com.example.test"))
    reject(lambda:validate_device({"result":{"hardwareProperties":{**old["result"]["hardwareProperties"],"reality":"simulated"},"connectionProperties":{"pairingState":"paired"}}}))
    reject(lambda:validate_device({"result":{"hardwareProperties":old["result"]["hardwareProperties"],"connectionProperties":{"pairingState":"unpaired"}}}))
    reject(lambda:validate_device({"result":{"hardwareProperties":{**old["result"]["hardwareProperties"],"udid":other},"properties":new["result"]["properties"]}}))
    reject(lambda:validate_device({"result":{"devices":[old["result"],new["result"]]}}))
    reject(lambda:validate_profile({**prof,"ExpirationDate":datetime.datetime(2000,1,1)},udid,"com.example.test"))
    print("SELECTED_DEVICE_PROFILE_VALIDATION_SYNTHETIC_TESTS_PASS 9 cases")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--device-json")
    p.add_argument("--profile-plist")
    p.add_argument("--bundle")
    p.add_argument("--entitlements")
    p.add_argument("--udid-output")
    a=p.parse_args()
    if a.self_test:return self_test()
    if not all((a.device_json,a.profile_plist,a.bundle,a.entitlements,a.udid_output)):p.error("all validation paths required")
    try:
        udid=validate_device(json.loads(pathlib.Path(a.device_json).read_text()))
        ent=validate_profile(plistlib.loads(pathlib.Path(a.profile_plist).read_bytes()),udid,a.bundle)
        pathlib.Path(a.entitlements).write_bytes(plistlib.dumps(ent))
        pathlib.Path(a.udid_output).write_text(udid+"\n")
        print("Verified selected paired physical iPhone hardware UDID is included in development profile:",udid)
    except (ValueError,KeyError,TypeError) as e:
        sys.exit(str(e))
if __name__=="__main__":main()
