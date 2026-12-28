import{o as i,c as r,a as t,T as S,R as N,U as J,i as P,b,n as A,h as _,k as K,C as Q,d as c,u as m,y as X,t as s,e as y,A as Y,g as $,F as C,w as Z,q as ee,r as T,j as te}from"./shared-DxiG99s_.js";import{s as oe}from"./shared-CNMK0Rrj.js";import{a as ne,s as z,W as ie}from"./shared-BVA1MzU3.js";import{b as ae,B as re,f as se,q as le,k as de,s as R,P as ce,p as ue}from"./shared-raVTjohU.js";import{s as me,F as U,C as D}from"./shared-Cpb8WX5r.js";import{S as B,U as he}from"./shared-DgO8ctzt.js";import{S as pe,F as be}from"./shared-f4XSfnxz.js";import{C as L}from"./shared-DNen_Ryk.js";import{C as j}from"./shared-DrlHSWgn.js";import{_ as F}from"./shared-DlAUqK2U.js";import{B as ve}from"./shared-BiLugpaO.js";import{E as fe}from"./shared-4jG-pYum.js";import{c as ke}from"./shared-BjSF7MjP.js";import{F as ye}from"./shared-DAwNOQtK.js";import{A as ge}from"./shared-CIcOvB11.js";import{D as xe}from"./shared-DtOXXG9i.js";import"./shared-p9ozcYHl.js";const qe={name:"info",size:24,node:[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["path",{d:"M12 16v-4",key:"1dtifu"}],["path",{d:"M12 8h.01",key:"e9boi3"}]]},E=ke(qe);var M={name:"MinusIcon",extends:ae};function _e(e){return we(e)||Se(e)||Ce(e)||$e()}function $e(){throw new TypeError(`Invalid attempt to spread non-iterable instance.
In order to be iterable, non-array objects must have a [Symbol.iterator]() method.`)}function Ce(e,o){if(e){if(typeof e=="string")return O(e,o);var n={}.toString.call(e).slice(8,-1);return n==="Object"&&e.constructor&&(n=e.constructor.name),n==="Map"||n==="Set"?Array.from(e):n==="Arguments"||/^(?:Ui|I)nt(?:8|16|32)(?:Clamped)?Array$/.test(n)?O(e,o):void 0}}function Se(e){if(typeof Symbol<"u"&&e[Symbol.iterator]!=null||e["@@iterator"]!=null)return Array.from(e)}function we(e){if(Array.isArray(e))return O(e)}function O(e,o){(o==null||o>e.length)&&(o=e.length);for(var n=0,d=Array(o);n<o;n++)d[n]=e[n];return d}function Ae(e,o,n,d,h,a){return i(),r("svg",S({width:"14",height:"14",viewBox:"0 0 14 14",fill:"none",xmlns:"http://www.w3.org/2000/svg"},e.pti()),_e(o[0]||(o[0]=[t("path",{d:"M13.2222 7.77778H0.777778C0.571498 7.77778 0.373667 7.69584 0.227806 7.54998C0.0819442 7.40412 0 7.20629 0 7.00001C0 6.79373 0.0819442 6.5959 0.227806 6.45003C0.373667 6.30417 0.571498 6.22223 0.777778 6.22223H13.2222C13.4285 6.22223 13.6263 6.30417 13.7722 6.45003C13.9181 6.5959 14 6.79373 14 7.00001C14 7.20629 13.9181 7.40412 13.7722 7.54998C13.6263 7.69584 13.4285 7.77778 13.2222 7.77778Z",fill:"currentColor"},null,-1)])),16)}M.render=Ae;var Te=`
    .p-checkbox {
        position: relative;
        display: inline-flex;
        user-select: none;
        vertical-align: bottom;
        width: dt('checkbox.width');
        height: dt('checkbox.height');
    }

    .p-checkbox-input {
        cursor: pointer;
        appearance: none;
        position: absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        width: 100%;
        height: 100%;
        padding: 0;
        margin: 0;
        opacity: 0;
        z-index: 1;
        outline: 0 none;
        border: 1px solid transparent;
        border-radius: dt('checkbox.border.radius');
    }

    .p-checkbox-box {
        display: flex;
        justify-content: center;
        align-items: center;
        border-radius: dt('checkbox.border.radius');
        border: 1px solid dt('checkbox.border.color');
        background: dt('checkbox.background');
        width: dt('checkbox.width');
        height: dt('checkbox.height');
        transition:
            background dt('checkbox.transition.duration'),
            color dt('checkbox.transition.duration'),
            border-color dt('checkbox.transition.duration'),
            box-shadow dt('checkbox.transition.duration'),
            outline-color dt('checkbox.transition.duration');
        outline-color: transparent;
        box-shadow: dt('checkbox.shadow');
    }

    .p-checkbox-icon {
        transition-duration: dt('checkbox.transition.duration');
        color: dt('checkbox.icon.color');
        font-size: dt('checkbox.icon.size');
        width: dt('checkbox.icon.size');
        height: dt('checkbox.icon.size');
    }

    .p-checkbox:not(.p-disabled):has(.p-checkbox-input:hover) .p-checkbox-box {
        border-color: dt('checkbox.hover.border.color');
    }

    .p-checkbox-checked .p-checkbox-box {
        border-color: dt('checkbox.checked.border.color');
        background: dt('checkbox.checked.background');
    }

    .p-checkbox-checked .p-checkbox-icon {
        color: dt('checkbox.icon.checked.color');
    }

    .p-checkbox-checked:not(.p-disabled):has(.p-checkbox-input:hover) .p-checkbox-box {
        background: dt('checkbox.checked.hover.background');
        border-color: dt('checkbox.checked.hover.border.color');
    }

    .p-checkbox-checked:not(.p-disabled):has(.p-checkbox-input:hover) .p-checkbox-icon {
        color: dt('checkbox.icon.checked.hover.color');
    }

    .p-checkbox:not(.p-disabled):has(.p-checkbox-input:focus-visible) .p-checkbox-box {
        border-color: dt('checkbox.focus.border.color');
        box-shadow: dt('checkbox.focus.ring.shadow');
        outline: dt('checkbox.focus.ring.width') dt('checkbox.focus.ring.style') dt('checkbox.focus.ring.color');
        outline-offset: dt('checkbox.focus.ring.offset');
    }

    .p-checkbox-checked:not(.p-disabled):has(.p-checkbox-input:focus-visible) .p-checkbox-box {
        border-color: dt('checkbox.checked.focus.border.color');
    }

    .p-checkbox.p-invalid > .p-checkbox-box {
        border-color: dt('checkbox.invalid.border.color');
    }

    .p-checkbox.p-variant-filled .p-checkbox-box {
        background: dt('checkbox.filled.background');
    }

    .p-checkbox-checked.p-variant-filled .p-checkbox-box {
        background: dt('checkbox.checked.background');
    }

    .p-checkbox-checked.p-variant-filled:not(.p-disabled):has(.p-checkbox-input:hover) .p-checkbox-box {
        background: dt('checkbox.checked.hover.background');
    }

    .p-checkbox.p-disabled {
        opacity: 1;
    }

    .p-checkbox.p-disabled .p-checkbox-box {
        background: dt('checkbox.disabled.background');
        border-color: dt('checkbox.checked.disabled.border.color');
    }

    .p-checkbox.p-disabled .p-checkbox-box .p-checkbox-icon {
        color: dt('checkbox.icon.disabled.color');
    }

    .p-checkbox-sm,
    .p-checkbox-sm .p-checkbox-box {
        width: dt('checkbox.sm.width');
        height: dt('checkbox.sm.height');
    }

    .p-checkbox-sm .p-checkbox-icon {
        font-size: dt('checkbox.icon.sm.size');
        width: dt('checkbox.icon.sm.size');
        height: dt('checkbox.icon.sm.size');
    }

    .p-checkbox-lg,
    .p-checkbox-lg .p-checkbox-box {
        width: dt('checkbox.lg.width');
        height: dt('checkbox.lg.height');
    }

    .p-checkbox-lg .p-checkbox-icon {
        font-size: dt('checkbox.icon.lg.size');
        width: dt('checkbox.icon.lg.size');
        height: dt('checkbox.icon.lg.size');
    }
`,ze={root:function(o){var n=o.instance,d=o.props;return["p-checkbox p-component",{"p-checkbox-checked":n.checked,"p-disabled":d.disabled,"p-invalid":n.$pcCheckboxGroup?n.$pcCheckboxGroup.$invalid:n.$invalid,"p-variant-filled":n.$variant==="filled","p-checkbox-sm p-inputfield-sm":d.size==="small","p-checkbox-lg p-inputfield-lg":d.size==="large"}]},box:"p-checkbox-box",input:"p-checkbox-input",icon:"p-checkbox-icon"},Ee=re.extend({name:"checkbox",style:Te,classes:ze}),Ie={name:"BaseCheckbox",extends:me,props:{value:null,binary:Boolean,indeterminate:{type:Boolean,default:!1},trueValue:{type:null,default:!0},falseValue:{type:null,default:!1},readonly:{type:Boolean,default:!1},required:{type:Boolean,default:!1},tabindex:{type:Number,default:null},inputId:{type:String,default:null},inputClass:{type:[String,Object],default:null},inputStyle:{type:Object,default:null},ariaLabelledby:{type:String,default:null},ariaLabel:{type:String,default:null}},style:Ee,provide:function(){return{$pcCheckbox:this,$parentInstance:this}}};function w(e){"@babel/helpers - typeof";return w=typeof Symbol=="function"&&typeof Symbol.iterator=="symbol"?function(o){return typeof o}:function(o){return o&&typeof Symbol=="function"&&o.constructor===Symbol&&o!==Symbol.prototype?"symbol":typeof o},w(e)}function Pe(e,o,n){return(o=Be(o))in e?Object.defineProperty(e,o,{value:n,enumerable:!0,configurable:!0,writable:!0}):e[o]=n,e}function Be(e){var o=Oe(e,"string");return w(o)=="symbol"?o:o+""}function Oe(e,o){if(w(e)!="object"||!e)return e;var n=e[Symbol.toPrimitive];if(n!==void 0){var d=n.call(e,o);if(w(d)!="object")return d;throw new TypeError("@@toPrimitive must return a primitive value.")}return(o==="string"?String:Number)(e)}function Ve(e){return De(e)||Ue(e)||Re(e)||Ne()}function Ne(){throw new TypeError(`Invalid attempt to spread non-iterable instance.
In order to be iterable, non-array objects must have a [Symbol.iterator]() method.`)}function Re(e,o){if(e){if(typeof e=="string")return V(e,o);var n={}.toString.call(e).slice(8,-1);return n==="Object"&&e.constructor&&(n=e.constructor.name),n==="Map"||n==="Set"?Array.from(e):n==="Arguments"||/^(?:Ui|I)nt(?:8|16|32)(?:Clamped)?Array$/.test(n)?V(e,o):void 0}}function Ue(e){if(typeof Symbol<"u"&&e[Symbol.iterator]!=null||e["@@iterator"]!=null)return Array.from(e)}function De(e){if(Array.isArray(e))return V(e)}function V(e,o){(o==null||o>e.length)&&(o=e.length);for(var n=0,d=Array(o);n<o;n++)d[n]=e[n];return d}var G={name:"Checkbox",extends:Ie,inheritAttrs:!1,emits:["change","focus","blur","update:indeterminate"],inject:{$pcCheckboxGroup:{default:void 0}},data:function(){return{d_indeterminate:this.indeterminate}},watch:{indeterminate:function(o){this.d_indeterminate=o,this.updateIndeterminate()}},mounted:function(){this.updateIndeterminate()},updated:function(){this.updateIndeterminate()},methods:{getPTOptions:function(o){var n=o==="root"?this.ptmi:this.ptm;return n(o,{context:{checked:this.checked,indeterminate:this.d_indeterminate,disabled:this.disabled}})},onChange:function(o){var n=this;if(!this.disabled&&!this.readonly){var d=this.$pcCheckboxGroup?this.$pcCheckboxGroup.d_value:this.d_value,h;this.binary?h=this.d_indeterminate?this.trueValue:this.checked?this.falseValue:this.trueValue:this.checked||this.d_indeterminate?h=d.filter(function(a){return!de(a,n.value)}):h=d?[].concat(Ve(d),[this.value]):[this.value],this.d_indeterminate&&(this.d_indeterminate=!1,this.$emit("update:indeterminate",this.d_indeterminate)),this.$pcCheckboxGroup?this.$pcCheckboxGroup.writeValue(h,o):this.writeValue(h,o),this.$emit("change",o)}},onFocus:function(o){this.$emit("focus",o)},onBlur:function(o){var n,d;this.$emit("blur",o),(n=(d=this.formField).onBlur)===null||n===void 0||n.call(d,o)},updateIndeterminate:function(){this.$refs.input&&(this.$refs.input.indeterminate=this.d_indeterminate)}},computed:{groupName:function(){return this.$pcCheckboxGroup?this.$pcCheckboxGroup.groupName:this.$formName},checked:function(){var o=this.$pcCheckboxGroup?this.$pcCheckboxGroup.d_value:this.d_value;return this.d_indeterminate?!1:this.binary?o===this.trueValue:le(this.value,o)},dataP:function(){return se(Pe({invalid:this.$invalid,checked:this.checked,disabled:this.disabled,filled:this.$variant==="filled"},this.size,this.size))}},components:{CheckIcon:ne,MinusIcon:M}},Le=["data-p-checked","data-p-indeterminate","data-p-disabled","data-p"],je=["id","value","name","checked","tabindex","disabled","readonly","required","aria-labelledby","aria-label","aria-invalid"],Fe=["data-p"];function Me(e,o,n,d,h,a){var k=N("CheckIcon"),l=N("MinusIcon");return i(),r("div",S({class:e.cx("root")},a.getPTOptions("root"),{"data-p-checked":a.checked,"data-p-indeterminate":h.d_indeterminate||void 0,"data-p-disabled":e.disabled,"data-p":a.dataP}),[t("input",S({ref:"input",id:e.inputId,type:"checkbox",class:[e.cx("input"),e.inputClass],style:e.inputStyle,value:e.value,name:a.groupName,checked:a.checked,tabindex:e.tabindex,disabled:e.disabled,readonly:e.readonly,required:e.required,"aria-labelledby":e.ariaLabelledby,"aria-label":e.ariaLabel,"aria-invalid":e.invalid||void 0,onFocus:o[0]||(o[0]=function(){return a.onFocus&&a.onFocus.apply(a,arguments)}),onBlur:o[1]||(o[1]=function(){return a.onBlur&&a.onBlur.apply(a,arguments)}),onChange:o[2]||(o[2]=function(){return a.onChange&&a.onChange.apply(a,arguments)})},a.getPTOptions("input")),null,16,je),t("div",S({class:e.cx("box")},a.getPTOptions("box"),{"data-p":a.dataP}),[J(e.$slots,"icon",{checked:a.checked,indeterminate:h.d_indeterminate,class:A(e.cx("icon")),dataP:a.dataP},function(){return[a.checked?(i(),P(k,S({key:0,class:e.cx("icon")},a.getPTOptions("icon"),{"data-p":a.dataP}),null,16,["class","data-p"])):h.d_indeterminate?(i(),P(l,S({key:1,class:e.cx("icon")},a.getPTOptions("icon"),{"data-p":a.dataP}),null,16,["class","data-p"])):b("",!0)]})],16,Fe)],16,Le)}G.render=Me;const Ge={class:"rq-vue-search"},He={class:"rq-vue-field rq-vue-query"},We=["aria-expanded"],Je={class:"rq-vue-toolbar"},Ke={class:"rq-vue-hint"},Qe={class:"rq-vue-hint"},Xe={key:0,class:"rq-vue-clear",href:"/requerimientos"},Ye={key:0,id:"rq-vue-more",class:"rq-vue-more"},Ze={class:"rq-vue-field"},et={class:"rq-vue-field"},tt={class:"rq-vue-field"},ot={class:"rq-vue-check"},nt={__name:"RequerimientosSearch",props:{options:{type:Object,required:!0}},setup(e){const o=e,n=_(o.options.q||""),d=_(o.options.clasificacion||""),h=_(o.options.year||"todos"),a=_(o.options.sort||"numero"),k=_(!!o.options.incluir_completados),l=_(!!o.options.modificados),v=_(!1);function g(){v.value=!1}K(()=>window.addEventListener("pageshow",g)),Q(()=>window.removeEventListener("pageshow",g));const u=$(()=>[...(o.options.years||[]).map(x=>({label:String(x),value:String(x)})),{label:"Todos los años",value:"todos"}]),f=[{label:"Todas",value:""},{label:"Servicios",value:"SER"},{label:"Bienes",value:"BIE"},{label:"Activos",value:"ACT"},{label:"Suministros",value:"SUM"}],H=[{label:"Número: mayor primero",value:"numero"},{label:"Número: menor primero",value:"numero_asc"},{label:"Aprobación más reciente",value:"fecha"},{label:"Monto: mayor primero",value:"monto"}];function W(){const x=new URLSearchParams;n.value.trim()&&x.set("q",n.value.trim()),d.value&&x.set("clasificacion",d.value),x.set("year",h.value||"todos"),x.set("sort",a.value||"numero"),k.value&&x.set("incluir_completados","true"),v.value=!0,window.location.assign("/requerimientos?"+x.toString())}return(x,p)=>(i(),r("form",{class:"rq-vue-card",role:"search","aria-label":"Buscar y filtrar requerimientos",onSubmit:Y(W,["prevent"])},[t("div",Ge,[t("div",He,[p[6]||(p[6]=t("label",{class:"rq-vue-query-label",for:"rq-vue-q"},"¿Qué requerimiento busca?",-1)),c(m(B),{class:"rq-vue-query-icon",size:18,"aria-hidden":"true"}),c(m(oe),{id:"rq-vue-q",modelValue:n.value,"onUpdate:modelValue":p[0]||(p[0]=q=>n.value=q),type:"search",placeholder:"Número, descripción, área o solicitante",autocomplete:"off"},null,8,["modelValue"])]),c(m(R),{class:"rq-vue-submit",type:"submit",disabled:v.value},{default:X(()=>[c(m(B),{size:16,"aria-hidden":"true"}),t("span",null,s(v.value?"Consultando…":"Buscar"),1)]),_:1},8,["disabled"]),t("button",{type:"button",class:"rq-vue-toggle","aria-expanded":l.value,"aria-controls":"rq-vue-more",onClick:p[1]||(p[1]=q=>l.value=!l.value)},[c(m(pe),{size:16,"aria-hidden":"true"}),t("span",null,s(l.value?"Ocultar filtros":"Más filtros"),1),c(m(L),{size:14,class:A({"is-open":l.value}),"aria-hidden":"true"},null,8,["class"])],8,We)]),t("div",Je,[t("span",Ke,[c(m(j),{size:13,"aria-hidden":"true"}),y(s(h.value==="todos"?"Todos los años":`Año ${h.value}`),1)]),t("span",Qe,s(k.value?"Aprobados y completados":"Solo aprobados"),1),e.options.modificados?(i(),r("a",Xe,"Limpiar búsqueda y filtros")):b("",!0)]),l.value?(i(),r("div",Ye,[t("div",Ze,[p[7]||(p[7]=t("label",{for:"rq-vue-class"},"Clasificación",-1)),c(m(z),{id:"rq-vue-class",modelValue:d.value,"onUpdate:modelValue":p[2]||(p[2]=q=>d.value=q),options:f,"option-label":"label","option-value":"value"},null,8,["modelValue"])]),t("div",et,[p[8]||(p[8]=t("label",{for:"rq-vue-year"},"Año",-1)),c(m(z),{id:"rq-vue-year",modelValue:h.value,"onUpdate:modelValue":p[3]||(p[3]=q=>h.value=q),options:u.value,"option-label":"label","option-value":"value"},null,8,["modelValue","options"])]),t("div",tt,[p[9]||(p[9]=t("label",{for:"rq-vue-sort"},"Ordenar por",-1)),c(m(z),{id:"rq-vue-sort",modelValue:a.value,"onUpdate:modelValue":p[4]||(p[4]=q=>a.value=q),options:H,"option-label":"label","option-value":"value"},null,8,["modelValue"])]),t("label",ot,[c(m(G),{modelValue:k.value,"onUpdate:modelValue":p[5]||(p[5]=q=>k.value=q),binary:"","input-id":"rq-vue-completed"},null,8,["modelValue"]),p[10]||(p[10]=t("span",null,"Incluir completados",-1))]),c(m(R),{type:"submit",label:v.value?"Consultando…":"Aplicar filtros",disabled:v.value,outlined:""},null,8,["label","disabled"])])):b("",!0)],32))}},it=["id","aria-labelledby"],at={class:"rq-item__main"},rt={class:"rq-item__header"},st={class:"rq-item__identity"},lt={class:"rq-item__icon"},dt={class:"rq-item__type"},ct=["id"],ut={class:"rq-item__details"},mt={class:"rq-item__amount"},ht={class:"rq-item__footer"},pt={class:"rq-item__action"},bt=["href"],vt={key:1,class:"rq-item__note"},ft={key:2,class:"rq-item__note"},kt=["aria-expanded","aria-controls"],yt={key:4,class:"rq-item__note"},gt={key:5,class:"rq-item__note"},xt={key:6,class:"rq-item__note"},qt=["id","action","data-confirm"],_t=["value"],$t=["value"],Ct=["for"],St=["id"],wt={key:0,label:"De esta área"},At=["value"],Tt={key:1,label:"Otras áreas"},zt=["value"],Et={class:"rq-item__suggestion"},It=["value"],Pt={key:2,class:"rq-item__help"},Bt={key:3,class:"rq-item__warning"},Ot={key:4,class:"rq-item__warning"},Vt=["for"],Nt=["id"],Rt=["disabled"],Ut={__name:"RequerimientoItem",props:{item:{type:Object,required:!0},canCreate:Boolean,returnUrl:String},setup(e){const o=e,n=_(!1),d=$(()=>[...o.item.tdrsArea,...o.item.tdrsOtras]),h=_(d.value.find(g=>g.sugerido)?.id||""),a=$(()=>d.value.find(g=>String(g.id)===String(h.value))),k=$(()=>["TDR","EETT"].includes(o.item.tipo)?o.item.tipo:""),l=$(()=>a.value&&k.value&&a.value.tipo!==k.value),v=$(()=>a.value?`¿Generar el expediente del requerimiento ${o.item.numero} con ${a.value.codigo}? El documento quedará vinculado y no podrá usarse en otro expediente.`:"");return(g,u)=>(i(),r("article",{id:`req-${e.item.numero}`,class:"rq-item","aria-labelledby":`req-title-${e.item.numero}`},[t("div",at,[t("div",rt,[t("div",st,[t("span",lt,[c(m(U),{size:19,"aria-hidden":"true"})]),t("div",null,[u[2]||(u[2]=t("span",{class:"rq-item__label"},"Requerimiento",-1)),t("strong",null,s(e.item.numero),1)]),t("span",dt,s(e.item.tipo==="DOCUMENTO_TECNICO"?"Documento técnico":e.item.tipo),1)]),t("span",{class:A(["rq-item__status",e.item.estado==="AP"?"approved":"completed"])},[c(m(D),{size:13,"aria-hidden":"true"}),y(" "+s(e.item.estado==="AP"?"Aprobado":"Completado"),1)],2)]),t("h3",{id:`req-title-${e.item.numero}`},s(e.item.objeto),9,ct),t("dl",ut,[t("div",null,[t("dt",null,[c(m(ve),{size:14,"aria-hidden":"true"}),u[3]||(u[3]=y("Área solicitante",-1))]),t("dd",null,s(e.item.area||"No disponible"),1)]),t("div",null,[t("dt",null,[c(m(he),{size:14,"aria-hidden":"true"}),u[4]||(u[4]=y("Solicitado por",-1))]),t("dd",null,s(e.item.solicitante||"No disponible"),1)]),t("div",null,[t("dt",null,[c(m(j),{size:14,"aria-hidden":"true"}),u[5]||(u[5]=y("Aprobado el",-1))]),t("dd",null,s(e.item.fecha),1)]),t("div",null,[t("dt",null,[c(m(ie),{size:14,"aria-hidden":"true"}),u[6]||(u[6]=y("Monto del pedido",-1))]),t("dd",mt,s(e.item.monto),1)])])]),t("footer",ht,[t("div",pt,[e.item.expedienteId&&e.item.expedienteAccesible?(i(),r("a",{key:0,class:"rq-item__link",href:`/expedientes/${e.item.expedienteId}`},[y("Ver expediente "+s(e.item.expedienteCodigo)+" ",1),c(m(fe),{size:15,"aria-hidden":"true"})],8,bt)):e.item.expedienteId?(i(),r("p",vt,[c(m(E),{size:16,"aria-hidden":"true"}),t("span",null,"Expediente "+s(e.item.expedienteCodigo)+" a cargo de otro analista.",1)])):e.item.estado==="CO"?(i(),r("p",ft,[c(m(D),{size:16,"aria-hidden":"true"}),u[7]||(u[7]=t("span",null,"Ya tiene una orden registrada en el ERP.",-1))])):e.canCreate&&d.value.length?(i(),r("button",{key:3,type:"button",class:"rq-item__link rq-item__link--primary","aria-expanded":n.value,"aria-controls":`req-link-${e.item.numero}`,onClick:u[0]||(u[0]=f=>n.value=!n.value)},[c(m(be),{size:17,"aria-hidden":"true"}),y(" "+s(n.value?"Cerrar selección":"Crear expediente")+" ",1),c(m(L),{size:15,class:A({"is-open":n.value}),"aria-hidden":"true"},null,8,["class"])],8,kt)):e.canCreate&&!e.item.manualAllowed?(i(),r("p",yt,[c(m(E),{size:16,"aria-hidden":"true"}),u[8]||(u[8]=t("span",null,"No hay un TDR/EETT que coincida automáticamente. Solicite apoyo a un analista.",-1))])):e.canCreate?(i(),r("p",gt,[c(m(E),{size:16,"aria-hidden":"true"}),u[9]||(u[9]=t("span",null,"Pendiente de un TDR/EETT conforme.",-1))])):(i(),r("p",xt,"Sin expediente generado."))])]),n.value&&!e.item.expedienteId?(i(),r("form",{key:0,id:`req-link-${e.item.numero}`,class:"rq-item__form",action:`/requerimientos/${encodeURIComponent(e.item.numero)}/crear-expediente`,method:"post","data-confirm":v.value,"data-busy-text":"Generando expediente…"},[t("input",{type:"hidden",name:"compania",value:e.item.compania},null,8,_t),t("input",{type:"hidden",name:"volver",value:e.returnUrl},null,8,$t),u[13]||(u[13]=t("div",{class:"rq-item__form-intro"},[t("strong",null,"Seleccione el documento que respalda este pedido"),t("p",null,"Compruebe el tipo, el área y el contenido antes de vincularlo.")],-1)),e.item.manualAllowed?(i(),r(C,{key:0},[t("label",{for:`tdr-${e.item.numero}`},"TDR/EETT conforme",8,Ct),Z(t("select",{id:`tdr-${e.item.numero}`,"onUpdate:modelValue":u[1]||(u[1]=f=>h.value=f),name:"tdr_firmado_id",required:""},[u[10]||(u[10]=t("option",{value:""},"Seleccione un documento",-1)),e.item.tdrsArea.length?(i(),r("optgroup",wt,[(i(!0),r(C,null,T(e.item.tdrsArea,f=>(i(),r("option",{key:f.id,value:f.id},s(f.sugerido?"★ Sugerido · ":"")+s(f.codigo)+" · "+s(f.nombre)+" · "+s(f.fecha),9,At))),128))])):b("",!0),e.item.tdrsOtras.length?(i(),r("optgroup",Tt,[(i(!0),r(C,null,T(e.item.tdrsOtras,f=>(i(),r("option",{key:f.id,value:f.id},s(f.codigo)+" · "+s(f.area)+" · "+s(f.nombre),9,zt))),128))])):b("",!0)],8,St),[[ee,h.value]])],64)):a.value?(i(),r(C,{key:1},[u[11]||(u[11]=t("span",{class:"rq-item__form-label"},"Documento sugerido automáticamente",-1)),t("div",Et,[c(m(U),{size:18,"aria-hidden":"true"}),t("span",null,[t("strong",null,s(a.value.codigo),1),t("small",null,s(a.value.nombre)+" · "+s(a.value.fecha),1)])]),t("input",{type:"hidden",name:"tdr_firmado_id",value:h.value},null,8,It)],64)):b("",!0),a.value?.sugerido?(i(),r("p",Pt,"Sugerido por coincidencia de nombre. Revise el documento antes de continuar.")):b("",!0),l.value?(i(),r("p",Bt,"Este pedido corresponde a "+s(k.value)+", pero eligió "+s(a.value.tipo)+".",1)):b("",!0),a.value?.otraArea?(i(),r("p",Ot,"El documento seleccionado pertenece a otra área: "+s(a.value.area)+".",1)):b("",!0),e.item.manualAllowed?(i(),r(C,{key:5},[t("label",{for:`motivo-${e.item.numero}`},[...u[12]||(u[12]=[y("Motivo de vinculación manual ",-1),t("small",null,"Obligatorio si elige un documento distinto al sugerido",-1)])],8,Vt),t("input",{id:`motivo-${e.item.numero}`,name:"motivo_vinculacion",maxlength:"2000",placeholder:"Explique por qué corresponde este documento"},null,8,Nt)],64)):b("",!0),t("button",{class:"rq-item__submit",type:"submit",disabled:!h.value},"Generar expediente",8,Rt)],8,qt)):b("",!0)],8,it))}},Dt=F(Ut,[["__scopeId","data-v-6143b371"]]),Lt={class:"rq-page"},jt={class:"rq-page__finder","aria-label":"Buscar requerimientos"},Ft={class:"rq-page__intro"},Mt={class:"rq-page__intro-icon"},Gt={key:0},Ht={key:0,class:"rq-page__notice rq-page__notice--guide",role:"status"},Wt={class:"rq-page__guide-icon"},Jt={href:"/tdr-eett#bandeja"},Kt={key:0,class:"rq-page__notice",role:"alert"},Qt={key:1,class:"rq-page__notice",role:"status"},Xt={key:2,class:"rq-page__results"},Yt={class:"rq-page__results-head"},Zt={key:0},eo=["href"],to={key:0,id:"requirements-grid",class:"rq-page__list"},oo={key:1,class:"rq-page__empty"},no={key:2,class:"rq-page__limit"},io={key:3,class:"rq-page__pagination","aria-label":"Páginas de requerimientos"},ao=["href"],ro={key:0,"aria-hidden":"true"},so={key:1,class:"current","aria-current":"page"},lo=["href"],co=["href"],uo={__name:"RequerimientosPage",props:{state:{type:Object,required:!0}},setup(e){const o=e,n=$(()=>o.state.pagination||{}),d=`${window.location.pathname}${window.location.search}`,h=$(()=>{const k=[];for(let l=1;l<=n.value.total_pages;l++)(l===1||l===n.value.total_pages||Math.abs(l-n.value.page)<=1)&&k.push(l);return k});function a(k){const l=new URLSearchParams(window.location.search);return l.set("page",String(k)),`/requerimientos?${l}`}return(k,l)=>(i(),r("div",Lt,[t("section",jt,[t("header",Ft,[t("span",Mt,[c(m(B),{size:23,"aria-hidden":"true"})]),l[0]||(l[0]=t("div",null,[t("span",{class:"rq-page__eyebrow"},"DEL PEDIDO AL EXPEDIENTE"),t("h2",null,"Encuentre su requerimiento"),t("p",null,"Consulte los pedidos de Spring y continúe con el documento que los respalda.")],-1)),e.state.canCreate?b("",!0):(i(),r("small",Gt,"Vista de consulta"))]),c(nt,{options:e.state.filters},null,8,["options"]),e.state.source==="erp"&&e.state.canCreate&&!e.state.hasTdr?(i(),r("div",Ht,[t("span",Wt,[c(m(ye),{size:19,"aria-hidden":"true"})]),l[2]||(l[2]=t("div",null,[t("strong",null,"¿Va a generar un expediente?"),t("p",null,"Necesita un TDR/EETT conforme y la confirmación de los documentos opcionales por el área usuaria.")],-1)),t("a",Jt,[l[1]||(l[1]=y("Ir a TDR/EETT ",-1)),c(m(ge),{size:15,"aria-hidden":"true"})])])):b("",!0)]),e.state.source==="error"?(i(),r("div",Kt,[l[3]||(l[3]=t("strong",null,"No fue posible consultar el ERP.",-1)),t("p",null,s(e.state.error||"Revise la conexión con el ERP Spring."),1)])):e.state.source!=="erp"?(i(),r("div",Qt,[...l[4]||(l[4]=[t("strong",null,"Integración ERP deshabilitada",-1),t("p",null,"Contacte a TI para consultar los requerimientos.",-1)])])):b("",!0),e.state.source==="erp"?(i(),r("div",Xt,[t("header",Yt,[t("div",null,[t("h2",null,[t("b",null,s(n.value.total_items),1),y(" "+s(n.value.total_items===1?"requerimiento":"requerimientos"),1)]),n.value.total_items?(i(),r("p",Zt,"Mostrando "+s(n.value.desde)+"–"+s(n.value.hasta)+" de "+s(n.value.total_items)+" · Año "+s(e.state.filters.year||"todos")+" · "+s(e.state.filters.incluir_completados?"Aprobados y completados":"Aprobados"),1)):b("",!0)]),e.state.exportUrl&&n.value.total_items?(i(),r("a",{key:0,class:"rq-page__export",href:e.state.exportUrl,download:""},[c(m(xe),{size:15,"aria-hidden":"true"}),l[5]||(l[5]=y(" Exportar a Excel",-1))],8,eo)):b("",!0)]),e.state.items.length?(i(),r("div",to,[(i(!0),r(C,null,T(e.state.items,v=>(i(),P(Dt,{key:`${v.compania}-${v.numero}`,item:v,"can-create":e.state.canCreate,"return-url":d},null,8,["item","can-create"]))),128))])):(i(),r("div",oo,[...l[6]||(l[6]=[t("strong",null,"No hay requerimientos que coincidan con la búsqueda.",-1),t("p",null,"Pruebe otro año, incluya los completados o cambie los filtros.",-1),t("a",{href:"/requerimientos"},"Limpiar filtros",-1)])])),n.value.limite_alcanzado?(i(),r("p",no,"El ERP alcanzó el límite de resultados de esta consulta. Use el número o un filtro más específico para encontrar pedidos anteriores.")):b("",!0),n.value.total_pages>1?(i(),r("nav",io,[n.value.has_prev?(i(),r("a",{key:0,href:a(n.value.page-1),rel:"prev"},"Anterior",8,ao)):b("",!0),(i(!0),r(C,null,T(h.value,(v,g)=>(i(),r(C,{key:v},[g&&v>h.value[g-1]+1?(i(),r("span",ro,"…")):b("",!0),v===n.value.page?(i(),r("span",so,s(v),1)):(i(),r("a",{key:2,href:a(v)},s(v),9,lo))],64))),128)),n.value.has_next?(i(),r("a",{key:1,href:a(n.value.page+1),rel:"next"},"Siguiente",8,co)):b("",!0)])):b("",!0)])):b("",!0)]))}},mo=F(uo,[["__scopeId","data-v-4dbdbdb8"]]),I=document.getElementById("rq-vue-root");if(I)try{const e=JSON.parse(I.dataset.state||"{}"),o=te(mo,{state:e});o.use(ce,ue),o.mount(I)}catch(e){console.error("No se pudo cargar la bandeja de requerimientos.",e)}
