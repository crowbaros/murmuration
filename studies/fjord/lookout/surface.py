import json
import os
from pathlib import Path

import unreal as u

root = "/Game/Vigil"
api = u.MaterialEditingLibrary
library = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
prop = u.MaterialProperty
types = u.CustomMaterialOutputType


def setp(obj, **kwargs):
    for key, val in kwargs.items():
        obj.set_editor_property(key, val)
    return obj


def asset(name):
    obj = library.load_asset(root + "/" + name)
    if not obj:
        raise ValueError(name)
    return obj


def item(name, sky):
    path = root + "/M_" + name
    if library.does_asset_exist(path):
        raise FileExistsError(path)
    mat = tools.create_asset("M_" + name, root, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise ValueError(name)
    return setp(
        mat,
        two_sided=True,
        shading_model=u.MaterialShadingModel.MSM_UNLIT
        if sky
        else u.MaterialShadingModel.MSM_DEFAULT_LIT,
        is_sky=sky,
    )


class Surface:
    def __init__(self, name):
        self.name = name
        self.mat = item(name, name == "Horizon")
        self.inputs = {}
        self.num = 0

    def node(self, kind, x, y, **args):
        return setp(
            api.create_material_expression(
                self.mat, getattr(u, "MaterialExpression" + kind), x, y
            ),
            **args,
        )

    def feed(self, name, kind, port="", **args):
        expr = self.node(kind, -1400, len(self.inputs) * 215 - 390, **args)
        self.inputs[name] = (expr, port)
        return expr

    def link(self, node, target):
        if not api.connect_material_property(node, "", getattr(prop, "MP_" + target)):
            raise ValueError(target)

    def constant(self, slot, val):
        self.link(self.node("Constant", -355, self.num * 184 - 350, r=val), slot)
        self.num += 1

    def shader(self, target, code, names=None):
        keys = names.split() if names else list(self.inputs)
        plugs = [setp(u.CustomInput(), input_name=k) for k in keys]
        width = (
            types.CMOT_FLOAT3
            if target in ["BASE_COLOR", "EMISSIVE_COLOR", "NORMAL"]
            else types.CMOT_FLOAT1
        )
        node = self.node(
            "Custom",
            -714,
            self.num * 192 - 441,
            description=target.title().replace("_", " "),
            inputs=plugs,
            code=code,
            output_type=width,
        )
        for k in keys:
            source, port = self.inputs[k]
            if not api.connect_material_expressions(source, port, node, k):
                raise ValueError(
                    (
                        self.name,
                        k,
                        target,
                        api.get_material_expression_input_names(node),
                    )
                )
        self.link(node, target)
        self.num += 1

    def packed(self):
        self.feed("Barbs", "TextureCoordinate", coordinate_index=0)
        self.feed("Finish", "TextureCoordinate", coordinate_index=1)
        dye = self.feed("Ink", "VertexColor")
        self.inputs["Relief"] = (dye, "A")

    def texture(self, key, name):
        self.feed(
            key, "TextureSampleParameter2D", texture=asset(name), parameter_name=name
        )

    def field(self, key, name):
        self.feed(
            key, "TextureObjectParameter", texture=asset(name), parameter_name=name
        )

    def close(self):
        if self.name in ("Eye", "Bill", "Orbit", "Legs", "Mantle", "Flights", "Ice"):
            setp(self.mat, used_with_skeletal_mesh=True)
        if not library.save_loaded_asset(self.mat, False):
            raise ValueError(self.name)
        return api.get_num_material_expressions(self.mat)


GRAIN = """
float pigment = Ink.r;
float along = Ink.g;
float across = abs(Ink.b * 2 - 1);
float sort = floor(Finish.x + .5);
float flight = step(17.5,sort);
float angle = .63 + .35 * pigment + .41 * along;
float path=Barbs.x - angle*abs(Barbs.y);
float2 alongShaft = float2(Barbs.x * 2.39 + pigment,Barbs.y * 3.65 + along*.09);
float3 grainMap = Texture2DSample(Weave,WeaveSampler,alongShaft).rgb-.5;
float lock=path*74.5+pigment*19.3+grainMap.r*.81;
float drift = .0018*grainMap.r+.00102*cos(lock*2.76+Barbs.y*174)+.00058*grainMap.g;
float tract = (path+drift)*lerp(777,442,flight);
float damp = 1-smoothstep(.21,.71,fwidth(tract));
float barb = damp*(.63*sin(6.28318*tract)+.37*cos(3.87*tract+1.16));
float2 keratin=float2((path+drift)*1.94+pigment*.75,Barbs.y*1.37+along*.11);
float3 fibers=Texture2DSample(Weave,WeaveSampler,keratin).rgb-.5;
float streak=1.42*fibers.g+.86*fibers.b+.76*grainMap.r;
float quill = (1-smoothstep(.00017,.00083,abs(Barbs.y))) * flight;
"""


def feather(name):
    s = Surface(name)
    s.packed()
    s.field("Weave", "Filaments")
    s.feed("Edge", "Fresnel", exponent=3.2, base_reflect_fraction=0.0)
    base = """
float3 color = lerp(float3(.006,.007,.010), float3(.025,.031,.042), pigment*pigment);
color *= .91+along*.17+across*.063;
color *= (sort==4 || sort==9 || sort==16) ? .55 : 1;
color *= (sort==0) ? .35 : 1;
color *= (sort==18 || sort==25) ? .57 : 1;
color *= (sort==3) ? .81 : 1;
color += float3(.003,.006,.011) * Edge * (.55+.45*pigment);
color += float3(.006,.009,.014) * quill;
float amount=(sort==2 || sort==4 || sort==9 || sort==16) ? 1.36 : (sort==3 ? 1.93 : (flight>0 ? 2.18 : 1.33));
color *= float3(1.09,1.045,1.0)*amount;
color *= (sort==16) ? 4.95 : 1;
color *= (sort==3) ? .86+.36*grainMap.r : 1;
color *= 1+.57*fibers.r+.24*grainMap.b;
color *= flight>0 ? float3(.93,1.013,.998) : float3(.926,.963,.935);
color *= 1+float3(.07,-.04,.07)*grainMap.g;
"""
    if name == "Ice":
        base = """
float3 color=lerp(float3(.004,.048,.096),float3(.016,.243,.373),smoothstep(.39,.97,along));
color *= lerp(.67,1.21,Ink.b)*(1-.42*smoothstep(.55,1.,across));
color += float3(.011,.082,.13)*quill;
color*=1.87+1.64*fibers.r+.47*grainMap.g;
"""
    s.shader(
        "BASE_COLOR",
        GRAIN
        + base
        + """
return color*(1+.179*barb+.236*streak)*(.406+.594*Relief);
""",
    )
    s.shader(
        "ROUGHNESS",
        GRAIN
        + """
return clamp(.634-.135*pigment+.052*barb+.043*streak-.063*flight-.056*quill+.06*across,.32,.72);
""",
        "Ink Finish Barbs Weave",
    )
    s.shader(
        "NORMAL",
        GRAIN
        + """
float split=sign(Barbs.y);
float grain=.049*barb+.092*streak+.056*grainMap.b;
float scale=lerp(.47,1.,flight);
return normalize(float3(grain*scale,split*(.064*across+.72*grain)*scale,1.));
""",
        "Ink Finish Barbs Weave",
    )
    s.shader("SPECULAR", "return (.152+.116*Ink.r)*(.63+.37*Relief);", "Ink Relief")
    s.shader("AMBIENT_OCCLUSION", "return .31+.69*Relief;", "Relief")
    return s.close()


def face(name):
    s = Surface(name)
    s.packed()
    if name == "Eye":
        s.feed("Wipe", "ScalarParameter", parameter_name="Blink", default_value=0.0)
        s.shader(
            "BASE_COLOR",
            """
float r=length(Barbs);
float t=atan2(Barbs.x,Barbs.y);
float iris=smoothstep(.578,.71,r)*(1.-smoothstep(.82,.98,r));
float3 brown=float3(.037,.024,.016)*(.84+.097*sin(34*t)+.12*cos(61*t));
float3 color=float3(.0018,.0023,.0036)+brown*iris*(.72-.62*Barbs.y);
float front=Barbs.x+Barbs.y*(.128-.211*Barbs.y)+Wipe*2.626-1.284;
float3 veil=lerp(float3(.04,.057,.076),float3(.126,.158,.192),smoothstep(-.81,.91,Barbs.y));
return lerp(color,veil,.882*smoothstep(-.115,.096,front));
""",
            "Barbs Wipe",
        )
        s.shader(
            "SPECULAR",
            "return .567*lerp(.165,.85,smoothstep(-.34,.45,Barbs.y));",
            "Barbs",
        )
        s.shader("ROUGHNESS", "return .136+.141*Wipe;", "Wipe")
    elif name == "Bill":
        s.field("Weave", "Filaments")
        structure = """
float kind=floor(Finish.x+.5);
float2 uv=float2(Barbs.x*1.89,Finish.y*.49+abs(Barbs.y)*.43);
float3 fiber=Texture2DSample(Weave,WeaveSampler,uv).rgb;
float2 deposit=uv*float2(1.56,2.17)+float2(.008*fiber.r,.004*fiber.g);
float3 flecks=Texture2DSample(Weave,WeaveSampler,deposit).rgb;
float3 striae=Texture2DSample(Weave,WeaveSampler,float2(uv.x*.51,uv.y*.84)+float2(.12,.079)).rgb;
float stria=smoothstep(.578,.702,striae.r)*smoothstep(.43,.63,fiber.b);
float wear=smoothstep(.516,.73,fiber.r+.27*(flecks.b-.5));
float rough=.39*(fiber.b-.5)+.27*(flecks.b-.5)+.12*(striae.g-.5);
"""
        s.shader(
            "BASE_COLOR",
            structure
            + """
float factor=kind==12 ? .027 : (kind==13 ? .85 : (kind==15 ? 4.59 : 1.29));
float3 base=float3(.019,.023,.028)*factor*(.33+.36*fiber.g+.29*fiber.r+.31*Relief+.16*flecks.b);
float3 polish=float3(.013,.016,.022)*(.46*stria+wear*wear*.52)*(kind==13?1.:.84);
return base*max(.47,1+.81*rough)+polish;
""",
            "Finish Barbs Relief Weave",
        )
        s.shader(
            "ROUGHNESS",
            structure
            + "return clamp(.519-.146*fiber.g+rough*.53+.038*(1-Relief),.29,.63);",
            "Barbs Finish Relief Weave",
        )
        s.shader(
            "NORMAL",
            structure
            + "return normalize(float3((flecks.b-.5)*.069,(fiber.g-.5)*.053+.057*rough,1));",
            "Barbs Finish Weave",
        )
        s.constant("SPECULAR", 0.394)
    else:
        s.shader(
            "BASE_COLOR",
            "return float3(.016,.021,.029)*(.58+.65*Ink.r)*(.66+.34*Relief);",
            "Ink Relief",
        )
        s.constant("SPECULAR", 0.426)
        s.constant("ROUGHNESS", 0.32 if name == "Orbit" else 0.49)
    return s.close()


def stone():
    s = Surface("Stone")
    s.packed()
    s.texture("Marble", "Gneiss")
    s.field("Slate", "Slate")
    s.feed("World", "WorldPosition")
    rock = """
float3 p=World*float3(.0364,-.0364,.0364)+float3(0,0,19.292);
float3 w=abs(normalize(cross(ddx(p),ddy(p))));
w*=w*w*w;
w/=max(.01,w.x+w.y+w.z);
float3 veins=w.x*Texture2DSample(Slate,SlateSampler,p.yz*float2(1,-1)).rgb
    +w.y*Texture2DSample(Slate,SlateSampler,p.xz*float2(1,-1)).rgb
    +w.z*Texture2DSample(Slate,SlateSampler,p.xy*float2(1,-1)).rgb;
"""
    s.shader(
        "BASE_COLOR",
        rock
        + """
float level=dot(Marble,float3(.32,.49,.19));
float3 slate=float3(.16,.192,.219)*(.086+.968*veins.r)*(.82+.88*level);
return lerp(slate,slate*float3(1.21,.95,.67),smoothstep(.174,.395,level))*(.27+.73*Relief);
""",
        "Marble World Slate Relief",
    )
    s.shader(
        "ROUGHNESS",
        rock + "return .375+.223*veins.b-.121*Marble.g;",
        "Marble World Slate",
    )
    s.shader(
        "NORMAL",
        rock
        + """
float x=ddx(veins.g);
float y=ddy(veins.g);
return normalize(float3(1.22*x,.84*y,1));
""",
        "World Slate",
    )
    s.constant("SPECULAR", 0.326)
    return s.close()


MOUNTAIN = """
float3 world=Shore*float3(.01,-.01,.01)+float3(0,0,5.3);
float range=length(world.xy);
float nearBank=1-smoothstep(399,679,range);
float damp=lerp(.34+.66*smoothstep(0,134,world.z),1,nearBank);
float scale=lerp(lerp(118,186,smoothstep(2390,2950,range)),24,nearBank);
float3 p=world/scale;
float2 q=float2(p.x+.47*p.y,p.z+.137*p.x+.38*p.y);
float3 crack=Texture2DSample(Shale,ShaleSampler,q*.37).rgb;
float2 fold=q+.19*crack.gr;
float3 cliff=Texture2DSample(Slate,SlateSampler,fold).rgb;
float3 scree=Texture2DSample(Shale,ShaleSampler,q*3.71).rgb;
float3 layer=lerp(cliff,scree,.09+.41*crack.r);
float3 rock=lerp(float3(.383,.398,.417),float3(.166,.197,.112),Ink.b*crack.b);
float vein=max(.02,layer.r+.43*(crack.g-.5));
float3 granite=rock*(.28+Ink.r)*vein*damp;
float snow=smoothstep(.014,.15,Ink.g)*smoothstep(.13,.638,Ink.g+(crack.r-.309)*.88+(cliff.g-.5)*1.42);
float3 face=lerp(granite,float3(.79,.85,.91),snow);
float d=pow(range/5000,1.14);
float mist=exp(-max(0,world.z)/141);
float along=saturate(range/10700);
float opacity=1-exp(-d*(.743+.36*mist)-.0035-.077*mist*smoothstep(220,820,range));
float gap=(world.x/world.y+.025)/.17;
float warm=exp(-gap*gap)*(along*along*1.49+.155*mist);
float3 light=float3(.029,.078,.197)+along*float3(.098,.145,.185)+warm*float3(.141,.094,.025);
"""

WATER = """
float2 waterPoint=Swells*400;
float depth=waterPoint.y;
float2 small=waterPoint/9.+ClockSec*float2(.0062,-.011)/9.;
float2 mid=waterPoint/24.+ClockSec*float2(-.0057,-.017)/24.;
float2 swell=waterPoint/48.+ClockSec*float2(.0056,-.036)/48.;
float lod=clamp(log2(max(.001,length(ddy(swell))))+9.1,0,10);
float fine=Texture2DSampleLevel(Ripples,RipplesSampler,small,lod+2.1).b-.5;
float across=Texture2DSampleLevel(Ripples,RipplesSampler,mid,lod+.96).g-.5;
float wave=Texture2DSampleLevel(Ripples,RipplesSampler,swell,lod).r-.5;
float open=1-smoothstep(64,482,depth);
float2 slope=float2(across*.057+.0031*sin(waterPoint.y*.37+waterPoint.x*.48+ClockSec*.22),
    wave*lerp(.089,.179,open)+open*(across*.098+fine*.051));
slope.y+=open*(.0085*cos(dot(waterPoint,float2(.16,.62))+ClockSec*.2027)
    +.0061*sin(dot(waterPoint,float2(-.217,.957))+ClockSec*.2856));
float3 incident=float3(-Sight.x,Sight.y,-Sight.z);
float3 n=normalize(float3(slope,1));
float3 reflected=reflect(incident,n);
float2 look=reflected.xz/max(.1,reflected.y);
float2 chart=float2(clamp(.5+look.x,.002,.998),.5);
float3 ridge=Texture2DSampleLevel(Snowline,SnowlineSampler,chart,1.2).rgb/3.;
float3 bank=smoothstep(ridge-float3(.006,.006,.021),ridge+float3(.006,.006,.009),look.y);
float2 coord=float2(.25+(2.150-atan2(1.51*look.x,1))/6.283185-ClockSec*.00007969,
                     .5-atan2(2.16*max(.002,look.y),length(float2(1.51*look.x,1)))/3.1415926);
float3 source=Texture2DSampleLevel(Sky,SkySampler,coord,4.5).rgb;
float3 light=source/max(.035,1.-source);
float3 reflectedSky=lerp(float3(.061,.114,.188),light,bank.b);
reflectedSky*=.913+.15*smoothstep(.0,.08,look.y);
float3 inlet=lerp(float3(.038,.077,.124),reflectedSky,bank.g);
float3 shadow=lerp(float3(.016,.028,.042),inlet,bank.r);
float fresnel=.0204+.9796*pow(1-saturate(dot(n,-incident)),5.);
return shadow*(.134+.504*fresnel)*float3(.837,.879,.912);
"""


def coast():
    s = Surface("Fells")
    s.feed("Ink", "VertexColor")
    s.feed("Shore", "WorldPosition")
    s.field("Slate", "Slate")
    s.field("Shale", "Shale")
    s.shader("BASE_COLOR", MOUNTAIN + "return face*(1-opacity);")
    s.shader(
        "EMISSIVE_COLOR",
        MOUNTAIN
        + """
return face*(1-opacity)*lerp(float3(.096,.158,.175),float3(.209,.257,.294),nearBank)+
   light*opacity*float3(1.04,1.184,1.175);
""",
    )
    s.constant("ROUGHNESS", 0.79)
    s.constant("SPECULAR", 0.138)
    result = {"Fells": s.close()}
    s = Surface("Grove")
    s.feed("Ink", "VertexColor")
    s.shader("BASE_COLOR", "return float3(.042,.057,.074)*(.52+Ink.x*.83);")
    s.shader("EMISSIVE_COLOR", "return float3(.009,.014,.018)*(.48+.52*Ink.r);", "Ink")
    s.constant("ROUGHNESS", 0.71)
    s.constant("SPECULAR", 0.167)
    result["Grove"] = s.close()
    s = Surface("Firth")
    setp(s.mat, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    s.feed("Swells", "TextureCoordinate")
    s.feed("Sight", "CameraVectorWS")
    s.feed("ClockSec", "ScalarParameter", parameter_name="Elapsed", default_value=0.0)
    s.field("Sky", "North")
    s.field("Ripples", "Ripples")
    s.field("Snowline", "Snowline")
    s.shader("EMISSIVE_COLOR", WATER)
    result["Firth"] = s.close()
    s = Surface("Horizon")
    s.field("Sky", "North")
    s.feed("Clouds", "TextureCoordinate")
    s.feed("ClockSec", "ScalarParameter", parameter_name="Elapsed", default_value=0.0)
    s.shader(
        "EMISSIVE_COLOR",
        """
float2 coord=Clouds-float2(ClockSec*.00007969,0);
float3 light=Texture2DSample(Sky,SkySampler,coord).rgb;
return light / max(.01,1.-light) * float3(1.031,.964,.906);
""",
    )
    result["Horizon"] = s.close()
    return result


def main():
    report = {}
    for n in ("Mantle", "Flights", "Ice"):
        report[n] = feather(n)
    for n in ("Eye", "Bill", "Orbit", "Legs"):
        report[n] = face(n)
    report["Stone"] = stone()
    report.update(coast())
    with (Path(os.environ["OUT"]) / "materials.json").open("x") as f:
        json.dump(report, f, indent=2)


main()
