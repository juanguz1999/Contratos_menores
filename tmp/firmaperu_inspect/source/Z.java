/*
 * Decompiled with CFR 0.152.
 * 
 * Could not load the following classes:
 *  X
 *  Y
 *  ac
 *  ae
 *  f
 *  o
 *  org.slf4j.Logger
 *  org.slf4j.LoggerFactory
 *  p
 *  x
 */
import java.io.File;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import pe.gob.pcm.sgtd.firmaperu.lib.dto.SignatureParameters;

/*
 * Duplicate member names - consider using --renamedupmembers true
 */
public class Z
implements ac {
    private static final Logger a = LoggerFactory.getLogger(Z.class);
    private final String a;
    private final String b;
    private X a;
    private Y a;
    private final String c;
    private boolean a;
    private String d;
    private String e;

    public Z(String string) {
        try {
            string = new f(string);
            this.a = ((f)string).a;
            this.b = ((f)string).b;
            this.a = ((f)string).a;
            this.c = ((f)string).c;
            this.a = ((f)string).a;
            return;
        }
        catch (Exception exception) {
            string = exception.getMessage();
            if (string == null) {
                string = "Credencial no v\u00e1lida.";
            }
            throw new Exception(string);
        }
    }

    public final void a(SignatureParameters signatureParameters, String object) {
        a.info("Tipo de ejecuci\u00f3n definida: ".concat(String.valueOf(object)));
        String string = g.b(this.b, signatureParameters.getVersion());
        if (string.equals("ok")) {
            if (g.a()) {
                int n = -1;
                switch (((String)object).hashCode()) {
                    case 2547: {
                        if (!((String)object).equals("PC")) break;
                        n = 0;
                        break;
                    }
                    case -2011809411: {
                        if (!((String)object).equals("MSCAPI")) break;
                        n = 1;
                        break;
                    }
                    case -542044626: {
                        if (!((String)object).equals("PlainSignature")) break;
                        n = 2;
                    }
                }
                switch (n) {
                    case 0: {
                        if (this.a.equals("Firmador GUI") || this.a.equals("Firmador") || this.a.equals("Firmador PC")) {
                            if (!new File(signatureParameters.getDocumentToSign()).exists()) {
                                this.a = false;
                                this.e = "El documento a firmar no est\u00e1 en: " + signatureParameters.getDocumentToSign();
                                return;
                            }
                            if (!(signatureParameters.getSignatureStyle() != 1 && signatureParameters.getSignatureStyle() != 2 && signatureParameters.getSignatureStyle() != 3 || new File(signatureParameters.getImageToStamp()).exists())) {
                                this.a = false;
                                this.e = "La imagen de estampado no est\u00e1 en: " + signatureParameters.getImageToStamp();
                                return;
                            }
                            Object object2 = signatureParameters.getCertificateFilter();
                            if (object2 == null || ((String)object2).equals("")) {
                                signatureParameters.setCertificateFilter(".*");
                            }
                            signatureParameters.setToken(this.c);
                            object = new ae(null, signatureParameters, this.a);
                            object.setLocationRelativeTo(null);
                            Y y = this.a;
                            boolean bl = signatureParameters.isBachtOperation();
                            object2 = object;
                            if (!bl && y.a) {
                                ((ae)object2).c = y.a;
                                ((ae)object2).a.setVisible(true);
                            } else {
                                ((ae)object2).a.setVisible(false);
                            }
                            a.info("Visualizar dialogo de certificados.");
                            object.setVisible(true);
                            this.a = ((ae)object).a;
                            this.d = ((ae)object).b;
                            signatureParameters.setToken(null);
                            return;
                        }
                        this.a = false;
                        this.e = "La credencial no fue emitida para uso del tipo Firmador, tipo de uso en la credencial: " + this.a;
                        return;
                    }
                    case 1: {
                        if (this.a.equals("Agente")) {
                            if (g.b().equals("Windows")) {
                                switch (signatureParameters.getSignatureFormat()) {
                                    case "PAdES": {
                                        object = new t(signatureParameters, this.a);
                                        ((t)object).a();
                                        this.a = ((t)object).a;
                                        if (this.a) {
                                            this.d = ((t)object).b;
                                            return;
                                        }
                                        this.e = ((t)object).a;
                                        return;
                                    }
                                    case "CAdES": {
                                        signatureParameters = new p(signatureParameters, this.a);
                                        signatureParameters.a();
                                        this.a = ((p)signatureParameters).a;
                                        if (this.a) {
                                            this.d = ((p)signatureParameters).b;
                                            return;
                                        }
                                        this.e = ((p)signatureParameters).a;
                                        return;
                                    }
                                    case "XAdES": {
                                        signatureParameters = new x(signatureParameters, this.a);
                                        signatureParameters.a();
                                        this.a = ((x)signatureParameters).a;
                                        if (this.a) {
                                            this.d = ((x)signatureParameters).b;
                                            return;
                                        }
                                        this.e = ((x)signatureParameters).a;
                                    }
                                }
                                return;
                            }
                            this.a = false;
                            this.e = "Sistema Operativo no soportado.";
                            return;
                        }
                        this.a = false;
                        this.e = "La credencial no fue emitida para uso del tipo Agente, tipo de uso en la credencial: " + this.a;
                        return;
                    }
                    case 2: {
                        this.a = false;
                        this.e = "PlainSignature no implementado.";
                    }
                }
                return;
            }
            this.a = false;
            this.e = "No se tiene acceso de escritura en " + o.d;
            return;
        }
        this.a = false;
        this.e = string;
    }

    public final boolean a() {
        return this.a;
    }

    public final String a() {
        return this.d;
    }

    public final String b() {
        return this.e;
    }
}
