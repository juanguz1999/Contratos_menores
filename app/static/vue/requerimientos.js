import{o as i,c as r,a as o,S as C,Q as O,T as W,i as T,b,n as A,h as _,k as Q,B as J,d as c,u,x as K,t as l,e as x,z as X,g as $,w as Y,q as Z,F as S,r as I,j as ee}from"./shared-DNcCK_WQ.js";import{s as te}from"./shared-DFji5CHu.js";import{a as oe,s as z,F as ne}from"./shared-DJvcWqup.js";import{b as ie,B as ae,f as re,q as se,k as le,s as N,P as de,p as ce}from"./shared-C0QTYkde.js";import{s as ue,F as pe,C as R}from"./shared-B4LJEjcF.js";import{S as P,U as he}from"./shared-CIQX28Eu.js";import{S as me,F as be}from"./shared-CDuLplur.js";import{C as D}from"./shared-Dc7AebMY.js";import{C as L}from"./shared-Cw1V3u6z.js";import{_ as j}from"./shared-DlAUqK2U.js";import{B as ve}from"./shared-COJqJz-K.js";import{W as fe}from"./shared-wfC3shLQ.js";import{E as ke}from"./shared-D2Wpmz_R.js";import{c as xe}from"./shared-BFZlrVcD.js";import{A as ye}from"./shared-B56_NW5v.js";import{D as ge}from"./shared-CWkX5O2Q.js";import"./shared-Ccx5Pw4v.js";const qe={name:"info",size:24,node:[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["path",{d:"M12 16v-4",key:"1dtifu"}],["path",{d:"M12 8h.01",key:"e9boi3"}]]},U=xe(qe);var F={name:"MinusIcon",extends:ie};function _e(e){return we(e)||Se(e)||Ce(e)||$e()}function $e(){throw new TypeError(`Invalid attempt to spread non-iterable instance.
In order to be iterable, non-array objects must have a [Symbol.iterator]() method.`)}function Ce(e,t){if(e){if(typeof e=="string")return B(e,t);var n={}.toString.call(e).slice(8,-1);return n==="Object"&&e.constructor&&(n=e.constructor.name),n==="Map"||n==="Set"?Array.from(e):n==="Arguments"||/^(?:Ui|I)nt(?:8|16|32)(?:Clamped)?Array$/.test(n)?B(e,t):void 0}}function Se(e){if(typeof Symbol<"u"&&e[Symbol.iterator]!=null||e["@@iterator"]!=null)return Array.from(e)}function we(e){if(Array.isArray(e))return B(e)}function B(e,t){(t==null||t>e.length)&&(t=e.length);for(var n=0,d=Array(t);n<t;n++)d[n]=e[n];return d}function Ae(e,t,n,d,h,a){return i(),r("svg",C({width:"14",height:"14",viewBox:"0 0 14 14",fill:"none",xmlns:"http://www.w3.org/2000/svg"},e.pti()),_e(t[0]||(t[0]=[o("path",{d:"M13.2222 7.77778H0.777778C0.571498 7.77778 0.373667 7.69584 0.227806 7.54998C0.0819442 7.40412 0 7.20629 0 7.00001C0 6.79373 0.0819442 6.5959 0.227806 6.45003C0.373667 6.30417 0.571498 6.22223 0.777778 6.22223H13.2222C13.4285 6.22223 13.6263 6.30417 13.7722 6.45003C13.9181 6.5959 14 6.79373 14 7.00001C14 7.20629 13.9181 7.40412 13.7722 7.54998C13.6263 7.69584 13.4285 7.77778 13.2222 7.77778Z",fill:"currentColor"},null,-1)])),16)}F.render=Ae;var Ie=`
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
`,ze={root:function(t){var n=t.instance,d=t.props;return["p-checkbox p-component",{"p-checkbox-checked":n.checked,"p-disabled":d.disabled,"p-invalid":n.$pcCheckboxGroup?n.$pcCheckboxGroup.$invalid:n.$invalid,"p-variant-filled":n.$variant==="filled","p-checkbox-sm p-inputfield-sm":d.size==="small","p-checkbox-lg p-inputfield-lg":d.size==="large"}]},box:"p-checkbox-box",input:"p-checkbox-input",icon:"p-checkbox-icon"},Ee=ae.extend({name:"checkbox",style:Ie,classes:ze}),Te={name:"BaseCheckbox",extends:ue,props:{value:null,binary:Boolean,indeterminate:{type:Boolean,default:!1},trueValue:{type:null,default:!0},falseValue:{type:null,default:!1},readonly:{type:Boolean,default:!1},required:{type:Boolean,default:!1},tabindex:{type:Number,default:null},inputId:{type:String,default:null},inputClass:{type:[String,Object],default:null},inputStyle:{type:Object,default:null},ariaLabelledby:{type:String,default:null},ariaLabel:{type:String,default:null}},style:Ee,provide:function(){return{$pcCheckbox:this,$parentInstance:this}}};function w(e){"@babel/helpers - typeof";return w=typeof Symbol=="function"&&typeof Symbol.iterator=="symbol"?function(t){return typeof t}:function(t){return t&&typeof Symbol=="function"&&t.constructor===Symbol&&t!==Symbol.prototype?"symbol":typeof t},w(e)}function Pe(e,t,n){return(t=Be(t))in e?Object.defineProperty(e,t,{value:n,enumerable:!0,configurable:!0,writable:!0}):e[t]=n,e}function Be(e){var t=Ve(e,"string");return w(t)=="symbol"?t:t+""}function Ve(e,t){if(w(e)!="object"||!e)return e;var n=e[Symbol.toPrimitive];if(n!==void 0){var d=n.call(e,t);if(w(d)!="object")return d;throw new TypeError("@@toPrimitive must return a primitive value.")}return(t==="string"?String:Number)(e)}function Oe(e){return De(e)||Ue(e)||Re(e)||Ne()}function Ne(){throw new TypeError(`Invalid attempt to spread non-iterable instance.
In order to be iterable, non-array objects must have a [Symbol.iterator]() method.`)}function Re(e,t){if(e){if(typeof e=="string")return V(e,t);var n={}.toString.call(e).slice(8,-1);return n==="Object"&&e.constructor&&(n=e.constructor.name),n==="Map"||n==="Set"?Array.from(e):n==="Arguments"||/^(?:Ui|I)nt(?:8|16|32)(?:Clamped)?Array$/.test(n)?V(e,t):void 0}}function Ue(e){if(typeof Symbol<"u"&&e[Symbol.iterator]!=null||e["@@iterator"]!=null)return Array.from(e)}function De(e){if(Array.isArray(e))return V(e)}function V(e,t){(t==null||t>e.length)&&(t=e.length);for(var n=0,d=Array(t);n<t;n++)d[n]=e[n];return d}var M={name:"Checkbox",extends:Te,inheritAttrs:!1,emits:["change","focus","blur","update:indeterminate"],inject:{$pcCheckboxGroup:{default:void 0}},data:function(){return{d_indeterminate:this.indeterminate}},watch:{indeterminate:function(t){this.d_indeterminate=t,this.updateIndeterminate()}},mounted:function(){this.updateIndeterminate()},updated:function(){this.updateIndeterminate()},methods:{getPTOptions:function(t){var n=t==="root"?this.ptmi:this.ptm;return n(t,{context:{checked:this.checked,indeterminate:this.d_indeterminate,disabled:this.disabled}})},onChange:function(t){var n=this;if(!this.disabled&&!this.readonly){var d=this.$pcCheckboxGroup?this.$pcCheckboxGroup.d_value:this.d_value,h;this.binary?h=this.d_indeterminate?this.trueValue:this.checked?this.falseValue:this.trueValue:this.checked||this.d_indeterminate?h=d.filter(function(a){return!le(a,n.value)}):h=d?[].concat(Oe(d),[this.value]):[this.value],this.d_indeterminate&&(this.d_indeterminate=!1,this.$emit("update:indeterminate",this.d_indeterminate)),this.$pcCheckboxGroup?this.$pcCheckboxGroup.writeValue(h,t):this.writeValue(h,t),this.$emit("change",t)}},onFocus:function(t){this.$emit("focus",t)},onBlur:function(t){var n,d;this.$emit("blur",t),(n=(d=this.formField).onBlur)===null||n===void 0||n.call(d,t)},updateIndeterminate:function(){this.$refs.input&&(this.$refs.input.indeterminate=this.d_indeterminate)}},computed:{groupName:function(){return this.$pcCheckboxGroup?this.$pcCheckboxGroup.groupName:this.$formName},checked:function(){var t=this.$pcCheckboxGroup?this.$pcCheckboxGroup.d_value:this.d_value;return this.d_indeterminate?!1:this.binary?t===this.trueValue:se(this.value,t)},dataP:function(){return re(Pe({invalid:this.$invalid,checked:this.checked,disabled:this.disabled,filled:this.$variant==="filled"},this.size,this.size))}},components:{CheckIcon:oe,MinusIcon:F}},Le=["data-p-checked","data-p-indeterminate","data-p-disabled","data-p"],je=["id","value","name","checked","tabindex","disabled","readonly","required","aria-labelledby","aria-label","aria-invalid"],Fe=["data-p"];function Me(e,t,n,d,h,a){var k=O("CheckIcon"),s=O("MinusIcon");return i(),r("div",C({class:e.cx("root")},a.getPTOptions("root"),{"data-p-checked":a.checked,"data-p-indeterminate":h.d_indeterminate||void 0,"data-p-disabled":e.disabled,"data-p":a.dataP}),[o("input",C({ref:"input",id:e.inputId,type:"checkbox",class:[e.cx("input"),e.inputClass],style:e.inputStyle,value:e.value,name:a.groupName,checked:a.checked,tabindex:e.tabindex,disabled:e.disabled,readonly:e.readonly,required:e.required,"aria-labelledby":e.ariaLabelledby,"aria-label":e.ariaLabel,"aria-invalid":e.invalid||void 0,onFocus:t[0]||(t[0]=function(){return a.onFocus&&a.onFocus.apply(a,arguments)}),onBlur:t[1]||(t[1]=function(){return a.onBlur&&a.onBlur.apply(a,arguments)}),onChange:t[2]||(t[2]=function(){return a.onChange&&a.onChange.apply(a,arguments)})},a.getPTOptions("input")),null,16,je),o("div",C({class:e.cx("box")},a.getPTOptions("box"),{"data-p":a.dataP}),[W(e.$slots,"icon",{checked:a.checked,indeterminate:h.d_indeterminate,class:A(e.cx("icon")),dataP:a.dataP},function(){return[a.checked?(i(),T(k,C({key:0,class:e.cx("icon")},a.getPTOptions("icon"),{"data-p":a.dataP}),null,16,["class","data-p"])):h.d_indeterminate?(i(),T(s,C({key:1,class:e.cx("icon")},a.getPTOptions("icon"),{"data-p":a.dataP}),null,16,["class","data-p"])):b("",!0)]})],16,Fe)],16,Le)}M.render=Me;const Ge={class:"rq-vue-search"},He={class:"rq-vue-field rq-vue-query"},We=["aria-expanded"],Qe={class:"rq-vue-toolbar"},Je={class:"rq-vue-hint"},Ke={class:"rq-vue-hint"},Xe={key:0,class:"rq-vue-clear",href:"/requerimientos"},Ye={key:0,id:"rq-vue-more",class:"rq-vue-more"},Ze={class:"rq-vue-field"},et={class:"rq-vue-field"},tt={class:"rq-vue-field"},ot={class:"rq-vue-check"},nt={__name:"RequerimientosSearch",props:{options:{type:Object,required:!0}},setup(e){const t=e,n=_(t.options.q||""),d=_(t.options.clasificacion||""),h=_(t.options.year||"todos"),a=_(t.options.sort||"numero"),k=_(!!t.options.incluir_completados),s=_(!!t.options.modificados),v=_(!1);function y(){v.value=!1}Q(()=>window.addEventListener("pageshow",y)),J(()=>window.removeEventListener("pageshow",y));const p=$(()=>[...(t.options.years||[]).map(g=>({label:String(g),value:String(g)})),{label:"Todos los años",value:"todos"}]),f=[{label:"Todas",value:""},{label:"Servicios",value:"SER"},{label:"Bienes",value:"BIE"},{label:"Activos",value:"ACT"},{label:"Suministros",value:"SUM"}],G=[{label:"Número: mayor primero",value:"numero"},{label:"Número: menor primero",value:"numero_asc"},{label:"Aprobación más reciente",value:"fecha"},{label:"Monto: mayor primero",value:"monto"}];function H(){const g=new URLSearchParams;n.value.trim()&&g.set("q",n.value.trim()),d.value&&g.set("clasificacion",d.value),g.set("year",h.value||"todos"),g.set("sort",a.value||"numero"),k.value&&g.set("incluir_completados","true"),v.value=!0,window.location.assign("/requerimientos?"+g.toString())}return(g,m)=>(i(),r("form",{class:"rq-vue-card",role:"search","aria-label":"Buscar y filtrar requerimientos",onSubmit:X(H,["prevent"])},[o("div",Ge,[o("div",He,[m[6]||(m[6]=o("label",{class:"rq-vue-query-label",for:"rq-vue-q"},"¿Qué requerimiento busca?",-1)),c(u(P),{class:"rq-vue-query-icon",size:18,"aria-hidden":"true"}),c(u(te),{id:"rq-vue-q",modelValue:n.value,"onUpdate:modelValue":m[0]||(m[0]=q=>n.value=q),type:"search",placeholder:"Número, descripción, área o solicitante",autocomplete:"off"},null,8,["modelValue"])]),c(u(N),{class:"rq-vue-submit",type:"submit",disabled:v.value},{default:K(()=>[c(u(P),{size:16,"aria-hidden":"true"}),o("span",null,l(v.value?"Consultando…":"Buscar"),1)]),_:1},8,["disabled"]),o("button",{type:"button",class:"rq-vue-toggle","aria-expanded":s.value,"aria-controls":"rq-vue-more",onClick:m[1]||(m[1]=q=>s.value=!s.value)},[c(u(me),{size:16,"aria-hidden":"true"}),o("span",null,l(s.value?"Ocultar filtros":"Más filtros"),1),c(u(D),{size:14,class:A({"is-open":s.value}),"aria-hidden":"true"},null,8,["class"])],8,We)]),o("div",Qe,[o("span",Je,[c(u(L),{size:13,"aria-hidden":"true"}),x(l(h.value==="todos"?"Todos los años":`Año ${h.value}`),1)]),o("span",Ke,l(k.value?"Aprobados y completados":"Solo aprobados"),1),e.options.modificados?(i(),r("a",Xe,"Limpiar búsqueda y filtros")):b("",!0)]),s.value?(i(),r("div",Ye,[o("div",Ze,[m[7]||(m[7]=o("label",{for:"rq-vue-class"},"Clasificación",-1)),c(u(z),{id:"rq-vue-class",modelValue:d.value,"onUpdate:modelValue":m[2]||(m[2]=q=>d.value=q),options:f,"option-label":"label","option-value":"value"},null,8,["modelValue"])]),o("div",et,[m[8]||(m[8]=o("label",{for:"rq-vue-year"},"Año",-1)),c(u(z),{id:"rq-vue-year",modelValue:h.value,"onUpdate:modelValue":m[3]||(m[3]=q=>h.value=q),options:p.value,"option-label":"label","option-value":"value"},null,8,["modelValue","options"])]),o("div",tt,[m[9]||(m[9]=o("label",{for:"rq-vue-sort"},"Ordenar por",-1)),c(u(z),{id:"rq-vue-sort",modelValue:a.value,"onUpdate:modelValue":m[4]||(m[4]=q=>a.value=q),options:G,"option-label":"label","option-value":"value"},null,8,["modelValue"])]),o("label",ot,[c(u(M),{modelValue:k.value,"onUpdate:modelValue":m[5]||(m[5]=q=>k.value=q),binary:"","input-id":"rq-vue-completed"},null,8,["modelValue"]),m[10]||(m[10]=o("span",null,"Incluir completados",-1))]),c(u(N),{type:"submit",label:v.value?"Consultando…":"Aplicar filtros",disabled:v.value,outlined:""},null,8,["label","disabled"])])):b("",!0)],32))}},it=["id","aria-labelledby"],at={class:"rq-item__main"},rt={class:"rq-item__header"},st={class:"rq-item__identity"},lt={class:"rq-item__icon"},dt={class:"rq-item__type"},ct=["id"],ut={class:"rq-item__details"},pt={class:"rq-item__amount"},ht={class:"rq-item__footer"},mt={class:"rq-item__action"},bt=["href"],vt={key:1,class:"rq-item__note"},ft={key:2,class:"rq-item__note"},kt=["aria-expanded","aria-controls"],xt={key:4,class:"rq-item__note"},yt={key:5,class:"rq-item__note"},gt=["id","action","data-confirm"],qt=["value"],_t=["value"],$t=["for"],Ct=["id"],St={key:0,label:"De esta área"},wt=["value"],At={key:1,label:"Otras áreas"},It=["value"],zt={key:0,class:"rq-item__help"},Et={key:1,class:"rq-item__warning"},Tt={key:2,class:"rq-item__warning"},Pt=["for"],Bt=["id"],Vt=["disabled"],Ot={__name:"RequerimientoItem",props:{item:{type:Object,required:!0},canCreate:Boolean,returnUrl:String},setup(e){const t=e,n=_(!1),d=$(()=>[...t.item.tdrsArea,...t.item.tdrsOtras]),h=_(d.value.find(y=>y.sugerido)?.id||""),a=$(()=>d.value.find(y=>String(y.id)===String(h.value))),k=$(()=>["TDR","EETT"].includes(t.item.tipo)?t.item.tipo:""),s=$(()=>a.value&&k.value&&a.value.tipo!==k.value),v=$(()=>a.value?`¿Generar el expediente del requerimiento ${t.item.numero} con ${a.value.codigo}? El documento quedará vinculado y no podrá usarse en otro expediente.`:"");return(y,p)=>(i(),r("article",{id:`req-${e.item.numero}`,class:"rq-item","aria-labelledby":`req-title-${e.item.numero}`},[o("div",at,[o("div",rt,[o("div",st,[o("span",lt,[c(u(pe),{size:19,"aria-hidden":"true"})]),o("div",null,[p[2]||(p[2]=o("span",{class:"rq-item__label"},"Requerimiento",-1)),o("strong",null,l(e.item.numero),1)]),o("span",dt,l(e.item.tipo==="DOCUMENTO_TECNICO"?"Documento técnico":e.item.tipo),1)]),o("span",{class:A(["rq-item__status",e.item.estado==="AP"?"approved":"completed"])},[c(u(R),{size:13,"aria-hidden":"true"}),x(" "+l(e.item.estado==="AP"?"Aprobado":"Completado"),1)],2)]),o("h3",{id:`req-title-${e.item.numero}`},l(e.item.objeto),9,ct),o("dl",ut,[o("div",null,[o("dt",null,[c(u(ve),{size:14,"aria-hidden":"true"}),p[3]||(p[3]=x("Área solicitante",-1))]),o("dd",null,l(e.item.area||"No disponible"),1)]),o("div",null,[o("dt",null,[c(u(he),{size:14,"aria-hidden":"true"}),p[4]||(p[4]=x("Solicitado por",-1))]),o("dd",null,l(e.item.solicitante||"No disponible"),1)]),o("div",null,[o("dt",null,[c(u(L),{size:14,"aria-hidden":"true"}),p[5]||(p[5]=x("Aprobado el",-1))]),o("dd",null,l(e.item.fecha),1)]),o("div",null,[o("dt",null,[c(u(fe),{size:14,"aria-hidden":"true"}),p[6]||(p[6]=x("Monto del pedido",-1))]),o("dd",pt,l(e.item.monto),1)])])]),o("footer",ht,[o("div",mt,[e.item.expedienteId&&e.item.expedienteAccesible?(i(),r("a",{key:0,class:"rq-item__link",href:`/expedientes/${e.item.expedienteId}`},[x("Ver expediente "+l(e.item.expedienteCodigo)+" ",1),c(u(ke),{size:15,"aria-hidden":"true"})],8,bt)):e.item.expedienteId?(i(),r("p",vt,[c(u(U),{size:16,"aria-hidden":"true"}),o("span",null,"Expediente "+l(e.item.expedienteCodigo)+" a cargo de otro analista.",1)])):e.item.estado==="CO"?(i(),r("p",ft,[c(u(R),{size:16,"aria-hidden":"true"}),p[7]||(p[7]=o("span",null,"Ya tiene una orden registrada en el ERP.",-1))])):e.canCreate&&d.value.length?(i(),r("button",{key:3,type:"button",class:"rq-item__link rq-item__link--primary","aria-expanded":n.value,"aria-controls":`req-link-${e.item.numero}`,onClick:p[0]||(p[0]=f=>n.value=!n.value)},[c(u(be),{size:17,"aria-hidden":"true"}),x(" "+l(n.value?"Cerrar selección":"Crear expediente")+" ",1),c(u(D),{size:15,class:A({"is-open":n.value}),"aria-hidden":"true"},null,8,["class"])],8,kt)):e.canCreate?(i(),r("p",xt,[c(u(U),{size:16,"aria-hidden":"true"}),p[8]||(p[8]=o("span",null,"Pendiente de un TDR/EETT conforme.",-1))])):(i(),r("p",yt,"Sin expediente generado."))])]),n.value&&!e.item.expedienteId?(i(),r("form",{key:0,id:`req-link-${e.item.numero}`,class:"rq-item__form",action:`/requerimientos/${encodeURIComponent(e.item.numero)}/crear-expediente`,method:"post","data-confirm":v.value,"data-busy-text":"Generando expediente…"},[o("input",{type:"hidden",name:"compania",value:e.item.compania},null,8,qt),o("input",{type:"hidden",name:"volver",value:e.returnUrl},null,8,_t),p[11]||(p[11]=o("div",{class:"rq-item__form-intro"},[o("strong",null,"Seleccione el documento que respalda este pedido"),o("p",null,"Compruebe el tipo, el área y el contenido antes de vincularlo.")],-1)),o("label",{for:`tdr-${e.item.numero}`},"TDR/EETT conforme",8,$t),Y(o("select",{id:`tdr-${e.item.numero}`,"onUpdate:modelValue":p[1]||(p[1]=f=>h.value=f),name:"tdr_firmado_id",required:""},[p[9]||(p[9]=o("option",{value:""},"Seleccione un documento",-1)),e.item.tdrsArea.length?(i(),r("optgroup",St,[(i(!0),r(S,null,I(e.item.tdrsArea,f=>(i(),r("option",{key:f.id,value:f.id},l(f.sugerido?"★ Sugerido · ":"")+l(f.codigo)+" · "+l(f.nombre)+" · "+l(f.fecha),9,wt))),128))])):b("",!0),e.item.tdrsOtras.length?(i(),r("optgroup",At,[(i(!0),r(S,null,I(e.item.tdrsOtras,f=>(i(),r("option",{key:f.id,value:f.id},l(f.codigo)+" · "+l(f.area)+" · "+l(f.nombre),9,It))),128))])):b("",!0)],8,Ct),[[Z,h.value]]),a.value?.sugerido?(i(),r("p",zt,"Sugerido por coincidencia de nombre. Revise el documento antes de continuar.")):b("",!0),s.value?(i(),r("p",Et,"Este pedido corresponde a "+l(k.value)+", pero eligió "+l(a.value.tipo)+".",1)):b("",!0),a.value?.otraArea?(i(),r("p",Tt,"El documento seleccionado pertenece a otra área: "+l(a.value.area)+".",1)):b("",!0),o("label",{for:`motivo-${e.item.numero}`},[...p[10]||(p[10]=[x("Motivo de vinculación manual ",-1),o("small",null,"Si no hay coincidencia clara",-1)])],8,Pt),o("input",{id:`motivo-${e.item.numero}`,name:"motivo_vinculacion",maxlength:"2000",placeholder:"Explique por qué corresponde este documento"},null,8,Bt),o("button",{class:"rq-item__submit",type:"submit",disabled:!h.value},"Generar expediente",8,Vt)],8,gt)):b("",!0)],8,it))}},Nt=j(Ot,[["__scopeId","data-v-a2b78691"]]),Rt={class:"rq-page"},Ut={class:"rq-page__finder","aria-label":"Buscar requerimientos"},Dt={class:"rq-page__intro"},Lt={class:"rq-page__intro-icon"},jt={key:0},Ft={key:0,class:"rq-page__notice rq-page__notice--guide",role:"status"},Mt={class:"rq-page__guide-icon"},Gt={href:"/tdr-eett#bandeja"},Ht={key:0,class:"rq-page__notice",role:"alert"},Wt={key:1,class:"rq-page__notice",role:"status"},Qt={key:2,class:"rq-page__results"},Jt={class:"rq-page__results-head"},Kt={key:0},Xt=["href"],Yt={key:0,id:"requirements-grid",class:"rq-page__list"},Zt={key:1,class:"rq-page__empty"},eo={key:2,class:"rq-page__limit"},to={key:3,class:"rq-page__pagination","aria-label":"Páginas de requerimientos"},oo=["href"],no={key:0,"aria-hidden":"true"},io={key:1,class:"current","aria-current":"page"},ao=["href"],ro=["href"],so={__name:"RequerimientosPage",props:{state:{type:Object,required:!0}},setup(e){const t=e,n=$(()=>t.state.pagination||{}),d=`${window.location.pathname}${window.location.search}`,h=$(()=>{const k=[];for(let s=1;s<=n.value.total_pages;s++)(s===1||s===n.value.total_pages||Math.abs(s-n.value.page)<=1)&&k.push(s);return k});function a(k){const s=new URLSearchParams(window.location.search);return s.set("page",String(k)),`/requerimientos?${s}`}return(k,s)=>(i(),r("div",Rt,[o("section",Ut,[o("header",Dt,[o("span",Lt,[c(u(P),{size:23,"aria-hidden":"true"})]),s[0]||(s[0]=o("div",null,[o("span",{class:"rq-page__eyebrow"},"DEL PEDIDO AL EXPEDIENTE"),o("h2",null,"Encuentre su requerimiento"),o("p",null,"Consulte los pedidos de Spring y continúe con el documento que los respalda.")],-1)),e.state.canCreate?b("",!0):(i(),r("small",jt,"Vista de consulta"))]),c(nt,{options:e.state.filters},null,8,["options"]),e.state.source==="erp"&&e.state.canCreate&&!e.state.hasTdr?(i(),r("div",Ft,[o("span",Mt,[c(u(ne),{size:19,"aria-hidden":"true"})]),s[2]||(s[2]=o("div",null,[o("strong",null,"¿Va a generar un expediente?"),o("p",null,"Necesita un TDR/EETT conforme y la confirmación de los documentos opcionales por el área usuaria.")],-1)),o("a",Gt,[s[1]||(s[1]=x("Ir a TDR/EETT ",-1)),c(u(ye),{size:15,"aria-hidden":"true"})])])):b("",!0)]),e.state.source==="error"?(i(),r("div",Ht,[s[3]||(s[3]=o("strong",null,"No fue posible consultar el ERP.",-1)),o("p",null,l(e.state.error||"Revise la conexión con el ERP Spring."),1)])):e.state.source!=="erp"?(i(),r("div",Wt,[...s[4]||(s[4]=[o("strong",null,"Integración ERP deshabilitada",-1),o("p",null,"Contacte a TI para consultar los requerimientos.",-1)])])):b("",!0),e.state.source==="erp"?(i(),r("div",Qt,[o("header",Jt,[o("div",null,[o("h2",null,[o("b",null,l(n.value.total_items),1),x(" "+l(n.value.total_items===1?"requerimiento":"requerimientos"),1)]),n.value.total_items?(i(),r("p",Kt,"Mostrando "+l(n.value.desde)+"–"+l(n.value.hasta)+" de "+l(n.value.total_items)+" · Año "+l(e.state.filters.year||"todos")+" · "+l(e.state.filters.incluir_completados?"Aprobados y completados":"Aprobados"),1)):b("",!0)]),e.state.exportUrl&&n.value.total_items?(i(),r("a",{key:0,class:"rq-page__export",href:e.state.exportUrl,download:""},[c(u(ge),{size:15,"aria-hidden":"true"}),s[5]||(s[5]=x(" Exportar a Excel",-1))],8,Xt)):b("",!0)]),e.state.items.length?(i(),r("div",Yt,[(i(!0),r(S,null,I(e.state.items,v=>(i(),T(Nt,{key:`${v.compania}-${v.numero}`,item:v,"can-create":e.state.canCreate,"return-url":d},null,8,["item","can-create"]))),128))])):(i(),r("div",Zt,[...s[6]||(s[6]=[o("strong",null,"No hay requerimientos que coincidan con la búsqueda.",-1),o("p",null,"Pruebe otro año, incluya los completados o cambie los filtros.",-1),o("a",{href:"/requerimientos"},"Limpiar filtros",-1)])])),n.value.limite_alcanzado?(i(),r("p",eo,"El ERP alcanzó el límite de resultados de esta consulta. Use el número o un filtro más específico para encontrar pedidos anteriores.")):b("",!0),n.value.total_pages>1?(i(),r("nav",to,[n.value.has_prev?(i(),r("a",{key:0,href:a(n.value.page-1),rel:"prev"},"Anterior",8,oo)):b("",!0),(i(!0),r(S,null,I(h.value,(v,y)=>(i(),r(S,{key:v},[y&&v>h.value[y-1]+1?(i(),r("span",no,"…")):b("",!0),v===n.value.page?(i(),r("span",io,l(v),1)):(i(),r("a",{key:2,href:a(v)},l(v),9,ao))],64))),128)),n.value.has_next?(i(),r("a",{key:1,href:a(n.value.page+1),rel:"next"},"Siguiente",8,ro)):b("",!0)])):b("",!0)])):b("",!0)]))}},lo=j(so,[["__scopeId","data-v-4dbdbdb8"]]),E=document.getElementById("rq-vue-root");if(E)try{const e=JSON.parse(E.dataset.state||"{}"),t=ee(lo,{state:e});t.use(de,ce),t.mount(E)}catch(e){console.error("No se pudo cargar la bandeja de requerimientos.",e)}
