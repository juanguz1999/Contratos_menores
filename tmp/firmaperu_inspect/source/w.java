/*
 * Decompiled with CFR 0.152.
 * 
 * Could not load the following classes:
 *  B
 *  H
 *  X
 *  aC
 *  ae
 *  eu.europa.esig.dss.alert.exception.AlertException
 *  eu.europa.esig.dss.cades.signature.CAdESTimestampParameters
 *  eu.europa.esig.dss.enumerations.CertificationPermission
 *  eu.europa.esig.dss.enumerations.DigestAlgorithm
 *  eu.europa.esig.dss.enumerations.SignatureLevel
 *  eu.europa.esig.dss.enumerations.SignaturePackaging
 *  eu.europa.esig.dss.enumerations.SignerTextHorizontalAlignment
 *  eu.europa.esig.dss.enumerations.SignerTextPosition
 *  eu.europa.esig.dss.enumerations.VisualSignatureRotation
 *  eu.europa.esig.dss.model.DSSDocument
 *  eu.europa.esig.dss.model.DSSException
 *  eu.europa.esig.dss.model.FileDocument
 *  eu.europa.esig.dss.model.SignatureValue
 *  eu.europa.esig.dss.model.ToBeSigned
 *  eu.europa.esig.dss.model.x509.CertificateToken
 *  eu.europa.esig.dss.pades.DSSFileFont
 *  eu.europa.esig.dss.pades.DSSFont
 *  eu.europa.esig.dss.pades.PAdESSignatureParameters
 *  eu.europa.esig.dss.pades.PAdESTimestampParameters
 *  eu.europa.esig.dss.pades.SignatureFieldParameters
 *  eu.europa.esig.dss.pades.SignatureImageParameters
 *  eu.europa.esig.dss.pades.SignatureImageTextParameters
 *  eu.europa.esig.dss.pades.signature.PAdESService
 *  eu.europa.esig.dss.pades.validation.PDFDocumentValidator
 *  eu.europa.esig.dss.service.NonceSource
 *  eu.europa.esig.dss.service.SecureRandomNonceSource
 *  eu.europa.esig.dss.service.http.commons.HostConnection
 *  eu.europa.esig.dss.service.http.commons.TimestampDataLoader
 *  eu.europa.esig.dss.service.http.commons.UserCredentials
 *  eu.europa.esig.dss.service.tsp.OnlineTSPSource
 *  eu.europa.esig.dss.spi.client.http.DataLoader
 *  eu.europa.esig.dss.spi.tsl.TrustedListsCertificateSource
 *  eu.europa.esig.dss.spi.x509.CommonCertificateSource
 *  eu.europa.esig.dss.spi.x509.tsp.TSPSource
 *  eu.europa.esig.dss.token.DSSPrivateKeyEntry
 *  eu.europa.esig.dss.token.SignatureTokenConnection
 *  eu.europa.esig.dss.validation.AdvancedSignature
 *  eu.europa.esig.dss.validation.CertificateVerifier
 *  eu.europa.esig.dss.validation.CommonCertificateVerifier
 *  eu.europa.esig.dss.validation.timestamp.TimestampToken
 *  l
 *  org.apache.hc.core5.http.HttpHost
 *  org.apache.pdfbox.pdmodel.PDDocument
 *  org.slf4j.Logger
 *  org.slf4j.LoggerFactory
 */
import eu.europa.esig.dss.alert.exception.AlertException;
import eu.europa.esig.dss.cades.signature.CAdESTimestampParameters;
import eu.europa.esig.dss.enumerations.CertificationPermission;
import eu.europa.esig.dss.enumerations.DigestAlgorithm;
import eu.europa.esig.dss.enumerations.SignatureLevel;
import eu.europa.esig.dss.enumerations.SignaturePackaging;
import eu.europa.esig.dss.enumerations.SignerTextHorizontalAlignment;
import eu.europa.esig.dss.enumerations.SignerTextPosition;
import eu.europa.esig.dss.enumerations.VisualSignatureRotation;
import eu.europa.esig.dss.model.DSSDocument;
import eu.europa.esig.dss.model.DSSException;
import eu.europa.esig.dss.model.FileDocument;
import eu.europa.esig.dss.model.SignatureValue;
import eu.europa.esig.dss.model.ToBeSigned;
import eu.europa.esig.dss.model.x509.CertificateToken;
import eu.europa.esig.dss.pades.DSSFileFont;
import eu.europa.esig.dss.pades.DSSFont;
import eu.europa.esig.dss.pades.PAdESSignatureParameters;
import eu.europa.esig.dss.pades.PAdESTimestampParameters;
import eu.europa.esig.dss.pades.SignatureFieldParameters;
import eu.europa.esig.dss.pades.SignatureImageParameters;
import eu.europa.esig.dss.pades.SignatureImageTextParameters;
import eu.europa.esig.dss.pades.signature.PAdESService;
import eu.europa.esig.dss.pades.validation.PDFDocumentValidator;
import eu.europa.esig.dss.service.NonceSource;
import eu.europa.esig.dss.service.SecureRandomNonceSource;
import eu.europa.esig.dss.service.http.commons.HostConnection;
import eu.europa.esig.dss.service.http.commons.TimestampDataLoader;
import eu.europa.esig.dss.service.http.commons.UserCredentials;
import eu.europa.esig.dss.service.tsp.OnlineTSPSource;
import eu.europa.esig.dss.spi.client.http.DataLoader;
import eu.europa.esig.dss.spi.tsl.TrustedListsCertificateSource;
import eu.europa.esig.dss.spi.x509.CommonCertificateSource;
import eu.europa.esig.dss.spi.x509.tsp.TSPSource;
import eu.europa.esig.dss.token.DSSPrivateKeyEntry;
import eu.europa.esig.dss.token.SignatureTokenConnection;
import eu.europa.esig.dss.validation.AdvancedSignature;
import eu.europa.esig.dss.validation.CertificateVerifier;
import eu.europa.esig.dss.validation.CommonCertificateVerifier;
import eu.europa.esig.dss.validation.timestamp.TimestampToken;
import java.awt.Color;
import java.awt.Component;
import java.io.File;
import java.security.cert.X509Certificate;
import java.util.Date;
import java.util.List;
import javax.swing.ImageIcon;
import javax.swing.SwingWorker;
import org.apache.hc.core5.http.HttpHost;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import pe.gob.pcm.sgtd.firmaperu.lib.dto.SignatureParameters;

/*
 * Duplicate member names - consider using --renamedupmembers true
 */
public class w
extends SwingWorker<Void, Void>
implements B {
    private static final Logger a = LoggerFactory.getLogger(w.class);
    private final ae a;
    private SignatureParameters a;
    private DSSPrivateKeyEntry a;
    private SignatureTokenConnection a;
    private CertificateToken a;
    private CertificateToken[] a;
    private TrustedListsCertificateSource a;
    private CommonCertificateVerifier a;
    private final X a;
    private String a;

    public w(ae ae2, X x) {
        this.a = ae2;
        this.a = x;
    }

    /*
     * Enabled aggressive block sorting
     * Enabled unnecessary exception pruning
     * Enabled aggressive exception aggregation
     */
    private Void a() {
        boolean bl = true;
        this.a = this.a.a;
        this.a = this.a.a;
        this.a = this.a.a;
        this.a.c.setVisible(false);
        this.a.b.setEnabled(true);
        this.a.a.setEnabled(true);
        try {
            File file;
            Object object;
            String string;
            w w2;
            block68: {
                Object object2;
                this.a.c("Firmando documento");
                w2 = this;
                Object object3 = g.a();
                a.info("Ruta de archivos temporales: " + ((File)object3).getPath());
                a.info("Obteniendo el certificado de firma.");
                w2.a = w2.a.getCertificate();
                a.info("Certificado de firma con CN: " + g.a(w2.a.getCertificate(), "CN="));
                a.info("Cargando ruta de certificaci\u00f3n.");
                w2.a = g.a(w2.a.getCertificateChain(), w2.a.getCertificate().getCertificate());
                object3 = new CommonCertificateSource();
                Object object4 = w2.a;
                int n = w2.a.length;
                for (int i = 0; i < n; ++i) {
                    object2 = object4[i];
                    object3.addCertificate((CertificateToken)object2);
                }
                w2.a = g.a(w2.a.getWebTsl(), w2.a.isVerifyTsl());
                a.info("Validando certificados de la ruta de certificaci\u00f3n.");
                object4 = g.a(w2.a, (CommonCertificateSource)object3, w2.a);
                if (!((String)object4).equals("")) {
                    a.warn("Ruta de certificaci\u00f3n no correcta.");
                    throw new Exception(((String)object4).replace(", ", "\n"));
                }
                a.info("Certificados v\u00e1lidos.");
                w2.a = g.a(w2.a);
                w2.a.i = "PAdES";
                w2.a.n = w2.a instanceof H ? "DNIe (con lector)" : "MSCAPI";
                if (w2.a.length == 1) {
                    w2.a.s = g.b(w2.a[0].getCertificate(), "CN=");
                    w2.a.r = "Sin especificar";
                } else {
                    w2.a.s = g.b(w2.a[0].getCertificate(), "CN=");
                    w2.a.r = g.a(w2.a[w2.a.length - 1].getCertificate(), "CN=");
                }
                bl = false;
                w2 = this;
                object3 = g.a(new File(w2.a.getDocumentToSign()));
                if (object3 != null) {
                    throw new Exception((String)object3);
                }
                if (w2.a.isVisiblePosition()) {
                    if (w2.a.getInvocationMode().equals("Firmador GUI")) {
                        object3 = new aC(null);
                        object4 = new ImageIcon(w.class.getResource("/images/icon.png"));
                        object3.setIconImage(((ImageIcon)object4).getImage());
                        object3.setLocationRelativeTo((Component)w2.a);
                        object3.a(w2.a.getTheme());
                        ((aC)object3).a = w2.a.getDocumentToSign();
                        ((aC)object3).b = w2.a.a;
                        object3.a(false);
                        ((aC)object3).a = false;
                        ((aC)object3).a = w2.a.getStampWordWrap();
                        ((aC)object3).b = w2.a.getStampTextSize();
                        object3.setAlwaysOnTop(true);
                        object3.setVisible(true);
                        if (((aC)object3).f) {
                            a.warn("Se cancel\u00f3 el proceso de firma digital");
                            throw new Exception("Operaci\u00f3n de firma digital cancelada");
                        }
                        if (!((aC)object3).c) {
                            a.warn("El documento no se puede renderizar");
                            throw new Exception("El documento no se puede renderizar");
                        }
                        w2.a.setSignatureReason(((aC)object3).e);
                        w2.a.setSignatureStyle(((aC)object3).d);
                        if (((aC)object3).d) {
                            w2.a.setImageToStamp(((aC)object3).f);
                            w2.a.setStampPage(((aC)object3).c);
                            w2.a.setPositionx((int)((aC)object3).a.getX());
                            w2.a.setPositiony((int)((aC)object3).a.getY());
                        }
                    } else {
                        object3 = new aC(null);
                        object4 = new ImageIcon(w.class.getResource("/images/icon.png"));
                        object3.setIconImage(((ImageIcon)object4).getImage());
                        object3.setLocationRelativeTo((Component)w2.a);
                        object3.a(w2.a.getTheme());
                        ((aC)object3).a = w2.a.getDocumentToSign();
                        ((aC)object3).b = w2.a.a;
                        object3.a(false);
                        ((aC)object3).a = true;
                        ((aC)object3).d = w2.a.getImageToStamp();
                        ((aC)object3).a = w2.a.getStampWordWrap();
                        ((aC)object3).b = w2.a.getStampTextSize();
                        object3.a(w2.a.getSignatureReason(), w2.a.getSignatureStyle(), w2.a.getRole());
                        object3.setAlwaysOnTop(true);
                        object3.setVisible(true);
                        if (((aC)object3).f) {
                            a.warn("Se cancel\u00f3 el proceso de firma digital");
                            throw new Exception("Operaci\u00f3n de firma digital cancelada");
                        }
                        if (!((aC)object3).c) {
                            a.warn("El documento no se puede renderizar");
                            throw new Exception("El documento no se puede renderizar");
                        }
                        if (((aC)object3).d) {
                            w2.a.setStampPage(((aC)object3).c);
                            w2.a.setPositionx((int)((aC)object3).a.getX());
                            w2.a.setPositiony((int)((aC)object3).a.getY());
                        }
                    }
                }
                object3 = new Date();
                object4 = w2.a.getSignatureReason();
                PAdESSignatureParameters pAdESSignatureParameters = new PAdESSignatureParameters();
                pAdESSignatureParameters.setDigestAlgorithm(DigestAlgorithm.SHA256);
                pAdESSignatureParameters.setSignaturePackaging(g.a(w2.a.getSignatureFormat(), w2.a.getSignaturePackaging()));
                pAdESSignatureParameters.setReason((String)object4);
                pAdESSignatureParameters.setContactInfo(w2.a.getContactInfo());
                pAdESSignatureParameters.setSignerName(g.a(w2.a.getCertificate().getCertificate()));
                pAdESSignatureParameters.setLocation(g.a());
                pAdESSignatureParameters.setSigningCertificate(w2.a);
                pAdESSignatureParameters.setCertificateChain(w2.a);
                if (w2.a.isCertificationSignature()) {
                    w2.a.v = "S\u00ed";
                    try {
                        PDDocument pDDocument = PDDocument.load((File)new File(w2.a.getDocumentToSign()));
                        object2 = null;
                        try {
                            if (!pDDocument.getSignatureDictionaries().isEmpty()) {
                                a.warn("No se puede firmar con opci\u00f3n de \u00fanico firmante, el documento a firmar ya contiene por lo menos una firma digital: " + w2.a.getDocumentToSign());
                                throw new Exception("No se puede firmar con opci\u00f3n de \u00fanico firmante, el documento a firmar ya contiene por lo menos una firma digital.");
                            }
                            pAdESSignatureParameters.setPermission(CertificationPermission.MINIMAL_CHANGES_PERMITTED);
                            pDDocument.close();
                        }
                        catch (Throwable throwable) {
                            Throwable throwable2 = throwable;
                            object2 = throwable;
                            throw throwable2;
                        }
                        finally {
                            if (pDDocument != null) {
                                if (object2 != null) {
                                    try {
                                        pDDocument.close();
                                    }
                                    catch (Throwable throwable) {
                                        ((Throwable)object2).addSuppressed(throwable);
                                    }
                                } else {
                                    pDDocument.close();
                                }
                            }
                        }
                    }
                    catch (Exception exception) {
                        throw new Exception(exception.getMessage());
                    }
                }
                if (w2.a.getSignatureStyle() > 0) {
                    a.info("Creando representaci\u00f3n gr\u00e1fica de la firma.");
                    SignatureImageTextParameters signatureImageTextParameters = new SignatureImageTextParameters();
                    object2 = new DSSFileFont(w2.getClass().getResourceAsStream("/fonts/OpenSansRegular.ttf"));
                    object2.setSize((float)w2.a.getStampTextSize());
                    signatureImageTextParameters.setFont((DSSFont)object2);
                    signatureImageTextParameters.setBackgroundColor(new Color(255, 255, 255, 0));
                    signatureImageTextParameters.setTextColor(new Color(0, 0, 0));
                    String string2 = "Firmado digitalmente por:\n" + g.a(g.a(w2.a.getCertificate().getCertificate(), "CN="), w2.a.getStampWordWrap() - 4);
                    object4 = "Motivo: ".concat(String.valueOf(object4));
                    object3 = "Fecha: " + g.a((Date)object3);
                    string = string2 + "\n" + (String)object4 + "\n" + (String)object3;
                    if (w2.a.getRole() != null && !w2.a.getRole().trim().equals("")) {
                        string = string + "\nCargo: " + w2.a.getRole();
                    }
                    string = g.a(string, w2.a.getStampWordWrap());
                    signatureImageTextParameters.setText(string);
                    object = new SignatureFieldParameters();
                    object.setOriginX((float)w2.a.getPositionx());
                    object.setOriginY((float)w2.a.getPositiony());
                    object.setPage(w2.a.getStampPage());
                    signatureImageTextParameters.setPadding(0.0f);
                    object3 = new SignatureImageParameters();
                    object3.setFieldParameters((SignatureFieldParameters)object);
                    object3.setBackgroundColor(new Color(255, 255, 255, 0));
                    object3.setZoom(31);
                    object3.setRotation(VisualSignatureRotation.AUTOMATIC);
                    switch (w2.a.getSignatureStyle()) {
                        case 1: {
                            signatureImageTextParameters.setSignerTextPosition(SignerTextPosition.RIGHT);
                            object3.setTextParameters(signatureImageTextParameters);
                            object3.setImage((DSSDocument)new FileDocument(w2.a.getImageToStamp()));
                            break;
                        }
                        case 2: {
                            signatureImageTextParameters.setSignerTextPosition(SignerTextPosition.BOTTOM);
                            signatureImageTextParameters.setSignerTextHorizontalAlignment(SignerTextHorizontalAlignment.LEFT);
                            object3.setTextParameters(signatureImageTextParameters);
                            object3.setImage((DSSDocument)new FileDocument(w2.a.getImageToStamp()));
                            break;
                        }
                        case 3: {
                            object3.setImage((DSSDocument)new FileDocument(w2.a.getImageToStamp()));
                            signatureImageTextParameters.setText(" ");
                            signatureImageTextParameters.setSignerTextPosition(SignerTextPosition.LEFT);
                            object3.setTextParameters(signatureImageTextParameters);
                            break;
                        }
                        case 4: {
                            object3.setTextParameters(signatureImageTextParameters);
                            break;
                        }
                        default: {
                            signatureImageTextParameters.setSignerTextPosition(SignerTextPosition.RIGHT);
                            object3.setTextParameters(signatureImageTextParameters);
                            object3.setImage((DSSDocument)new FileDocument(w2.a.getImageToStamp()));
                        }
                    }
                    pAdESSignatureParameters.setImageParameters((SignatureImageParameters)object3);
                }
                switch (w2.a.getSignatureLevel()) {
                    case "B": {
                        pAdESSignatureParameters.setSignatureLevel(SignatureLevel.PAdES_BASELINE_B);
                        a.info("Formato y nivel de firma: PAdES_BASELINE_B");
                        break;
                    }
                    case "T": {
                        pAdESSignatureParameters.setSignatureLevel(SignatureLevel.PAdES_BASELINE_T);
                        a.info("Formato y nivel de firma: PAdES_BASELINE_T");
                        break;
                    }
                    case "LTA": {
                        pAdESSignatureParameters.setSignatureLevel(SignatureLevel.PAdES_BASELINE_LTA);
                        a.info("Formato y nivel de firma: PAdES_BASELINE_LTA");
                        break;
                    }
                    default: {
                        pAdESSignatureParameters.setSignatureLevel(SignatureLevel.PAdES_BASELINE_B);
                        a.info("Formato y nivel de firma: PAdES_BASELINE_B");
                    }
                }
                w2.a.j = w2.a.getSignatureLevel();
                w2.a.l = pAdESSignatureParameters.getSignaturePackaging().equals((Object)SignaturePackaging.ENVELOPED) || pAdESSignatureParameters.getSignaturePackaging().equals((Object)SignaturePackaging.ENVELOPING) ? "S\u00ed" : "No";
                String string3 = new PAdESService((CertificateVerifier)w2.a);
                if (pAdESSignatureParameters.getSignatureLevel() != SignatureLevel.PAdES_BASELINE_B) {
                    a.info("La firma se generar\u00e1 usando TSA: " + w2.a.getWebTsa());
                    PAdESTimestampParameters pAdESTimestampParameters = new PAdESTimestampParameters();
                    pAdESTimestampParameters.setDigestAlgorithm(DigestAlgorithm.SHA256);
                    pAdESSignatureParameters.setArchiveTimestampParameters((CAdESTimestampParameters)pAdESTimestampParameters);
                    pAdESSignatureParameters.setContentTimestampParameters((CAdESTimestampParameters)pAdESTimestampParameters);
                    pAdESSignatureParameters.setSignatureTimestampParameters((CAdESTimestampParameters)pAdESTimestampParameters);
                    OnlineTSPSource onlineTSPSource = new OnlineTSPSource(w2.a.getWebTsa());
                    onlineTSPSource.setNonceSource((NonceSource)new SecureRandomNonceSource());
                    object4 = new TimestampDataLoader();
                    if (!w2.a.getUserTsa().equals("") && !w2.a.getPasswordTsa().equals("")) {
                        object3 = new HttpHost(w2.a.getWebTsa());
                        string = new HostConnection();
                        string.setHost(object3.getHostName());
                        object = new UserCredentials();
                        object.setUsername(w2.a.getUserTsa());
                        object.setPassword(w2.a.getPasswordTsa());
                        object4.addAuthentication((HostConnection)string, (UserCredentials)object);
                    }
                    onlineTSPSource.setDataLoader((DataLoader)object4);
                    string3.setTspSource((TSPSource)onlineTSPSource);
                }
                file = new File(w2.a.getDocumentToSign());
                DSSDocument dSSDocument = g.a(file, w2.a.getGd());
                try {
                    a.info("Generando la informaci\u00f3n para firmar.");
                    object4 = string3.getDataToSign(dSSDocument, pAdESSignatureParameters);
                }
                catch (DSSException dSSException) {
                    throw new Exception(dSSException.getMessage());
                }
                try {
                    a.info("Se est\u00e1 enviando la informaci\u00f3n para firmar al m\u00f3dulo criptogr\u00e1fico.");
                    w2.a.setAlwaysOnTop(false);
                    object3 = w2.a.sign((ToBeSigned)object4, pAdESSignatureParameters.getDigestAlgorithm(), w2.a);
                    w2.a.setAlwaysOnTop(true);
                    a.info("Se recibi\u00f3 la informaci\u00f3n firmada del m\u00f3dulo criptogr\u00e1fico.");
                }
                catch (DSSException dSSException) {
                    w2.a.setAlwaysOnTop(true);
                    a.error(dSSException.getMessage());
                    throw new Exception("Operaci\u00f3n de firma digital cancelada.");
                }
                try {
                    a.info("Insertando la firma en el documento.");
                    try {
                        string = string3.signDocument(dSSDocument, pAdESSignatureParameters, (SignatureValue)object3);
                    }
                    catch (Exception exception) {
                        object = exception;
                        if (exception instanceof AlertException) {
                            g.a();
                            string = string3.signDocument(dSSDocument, pAdESSignatureParameters, (SignatureValue)object3);
                        }
                        if (!((Throwable)object).getMessage().contains("not enough space")) throw new Exception(((Throwable)object).getMessage());
                        pAdESSignatureParameters.setContentSize(18944);
                        string = string3.signDocument(dSSDocument, pAdESSignatureParameters, (SignatureValue)object3);
                    }
                    if (pAdESSignatureParameters.getSignatureLevel() != SignatureLevel.PAdES_BASELINE_B) {
                        object = new PDFDocumentValidator((DSSDocument)string);
                        object.setCertificateVerifier((CertificateVerifier)w2.a);
                        List list = object.getSignatures();
                        List list2 = ((AdvancedSignature)list.get(list.size() - 1)).getSignatureTimestamps();
                        object3 = (TimestampToken)list2.get(list2.size() - 1);
                        object4 = w2.a(((CertificateToken)object3.getCertificates().get(object3.getCertificates().size() - 1)).getCertificate());
                        a.warn("\u00daltima firma de sello de tiempo: " + g.a(object3.getGenerationTime()));
                        if (((Object)object4).length == 1) {
                            w2.a.u = g.b(object4[0].getCertificate(), "CN=");
                            w2.a.t = "Sin especificar";
                            break block68;
                        } else {
                            w2.a.u = g.b(object4[0].getCertificate(), "CN=");
                            Object object5 = object4;
                            w2.a.t = g.a(object5[((Object)object5).length - 1].getCertificate(), "CN=");
                        }
                        break block68;
                    }
                    w2.a.u = "Sin especificar";
                    w2.a.t = "Sin especificar";
                }
                catch (DSSException dSSException) {
                    a.warn("Error al generar el documento con la informaci\u00f3n firmada.");
                    throw new Exception(dSSException.getMessage());
                }
            }
            object = g.a(w2.a.getSignatureFormat(), w2.a.getSignaturePackaging(), file.getParent(), file.getName());
            string.save((String)object);
            w2.a.b = object;
            a.info("EL documento fue firmado satisfactoriamente.");
            w2.a.m = g.b(file.getName());
            l.a((X)w2.a);
            this.a.d("Documento firmado");
            return null;
        }
        catch (Exception exception) {
            if (bl) {
                try {
                    Thread.sleep(500L);
                }
                catch (InterruptedException interruptedException) {}
                ae.a().show(this.a.a, "certificates");
            }
            this.a = exception.getMessage();
            this.cancel(true);
        }
        return null;
    }

    @Override
    protected void done() {
        this.a.b.setEnabled(true);
        this.a.a.setEnabled(true);
        if (this.isCancelled()) {
            this.a.e("Se cancel\u00f3 el proceso de firma digital");
            if (!this.a.contains("Operaci\u00f3n de firma digital cancelada")) {
                this.a.a(this.a);
                return;
            }
        } else {
            try {
                Thread.sleep(2000L);
            }
            catch (InterruptedException interruptedException) {}
            this.a.a = true;
            this.a.dispose();
        }
    }

    private CertificateToken[] a(X509Certificate x509Certificate) {
        a.info("Validando el certificado de la TSA.");
        x509Certificate = new CertificateToken(x509Certificate);
        a.info("El Certificado TSA es " + g.a(x509Certificate.getCertificate(), "CN="));
        CertificateToken[] certificateTokenArray = g.a(null, x509Certificate.getCertificate());
        CommonCertificateSource commonCertificateSource = new CommonCertificateSource();
        Object object = certificateTokenArray;
        int n = certificateTokenArray.length;
        for (int i = 0; i < n; ++i) {
            CertificateToken certificateToken = object[i];
            commonCertificateSource.addCertificate(certificateToken);
        }
        object = g.a(this.a, commonCertificateSource, (CertificateToken)x509Certificate);
        if (!((String)object).equals("")) {
            throw new Exception(((String)object).replace(", ", "\n"));
        }
        a.info("El certificado de la TSA es v\u00e1lido.");
        return certificateTokenArray;
    }

    @Override
    protected /* synthetic */ Object doInBackground() {
        return this.a();
    }
}
