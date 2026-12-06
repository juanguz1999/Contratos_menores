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
 *  pe.gob.pcm.sgtd.firmaperu.lib.common.ClientUtils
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
import pe.gob.pcm.sgtd.firmaperu.lib.common.ClientUtils;
import pe.gob.pcm.sgtd.firmaperu.lib.dto.SignatureParameters;

/*
 * Duplicate member names - consider using --renamedupmembers true
 */
public class v
extends SwingWorker<Void, Void>
implements B {
    private static final Logger a = LoggerFactory.getLogger(v.class);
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

    public v(ae ae2, X x) {
        this.a = ae2;
        this.a = x;
    }

    private Void a() {
        boolean bl = true;
        this.a = this.a.a;
        this.a = this.a.a;
        this.a = this.a.a;
        this.a.c.setVisible(false);
        this.a.b.setEnabled(true);
        this.a.a.setEnabled(true);
        try {
            this.a.c("Firmando documentos");
            v v2 = this;
            File file = g.a();
            a.info("Ruta de archivos temporales: " + file.getPath());
            a.info("Obteniendo el certificado de firma.");
            v2.a = v2.a.getCertificate();
            a.info("Certificado de firma con CN: " + g.a(v2.a.getCertificate(), "CN="));
            a.info("Cargando ruta de certificaci\u00f3n.");
            v2.a = g.a(v2.a.getCertificateChain(), v2.a.getCertificate().getCertificate());
            file = new CommonCertificateSource();
            Object object = v2.a;
            int n = v2.a.length;
            for (int i = 0; i < n; ++i) {
                CertificateToken certificateToken = object[i];
                file.addCertificate(certificateToken);
            }
            v2.a = g.a(v2.a.getWebTsl(), v2.a.isVerifyTsl());
            a.info("Validando certificados de la ruta de certificaci\u00f3n.");
            object = g.a(v2.a, (CommonCertificateSource)file, v2.a);
            if (!((String)object).equals("")) {
                a.warn("Ruta de certificaci\u00f3n no correcta.");
                throw new Exception(((String)object).replace(", ", "\n"));
            }
            a.info("Certificados v\u00e1lidos.");
            v2.a = g.a(v2.a);
            v2.a.i = "PAdES";
            v2.a.n = v2.a instanceof H ? "DNIe (con lector)" : "MSCAPI";
            if (v2.a.length == 1) {
                v2.a.s = g.b(v2.a[0].getCertificate(), "CN=");
                v2.a.r = "Sin especificar";
            } else {
                v2.a.s = g.b(v2.a[0].getCertificate(), "CN=");
                v2.a.r = g.a(v2.a[v2.a.length - 1].getCertificate(), "CN=");
            }
            bl = false;
            this.a();
            this.a.d("Documentos firmados");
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

    /*
     * Enabled aggressive block sorting
     * Enabled unnecessary exception pruning
     * Enabled aggressive exception aggregation
     */
    private void a() {
        ClientUtils.cleanDir((String)this.a.getOutputDirectory());
        int n = 0;
        File[] fileArray = g.a(this.a.getDocumentToSign(), "pdf");
        boolean bl = false;
        File[] fileArray2 = fileArray;
        int n2 = fileArray.length;
        int n3 = 0;
        while (true) {
            Object object;
            Object object2;
            File file;
            block63: {
                Object object3;
                Throwable throwable;
                Object object4;
                Object object5;
                if (n3 >= n2) {
                    this.a.b = this.a.getOutputDirectory();
                    return;
                }
                file = fileArray2[n3];
                if (this.isCancelled()) {
                    throw new Exception("Error, operaci\u00f3n de firma digital cancelada.");
                }
                object2 = g.a(file);
                if (object2 != null) {
                    throw new Exception((String)object2);
                }
                this.a.f("Firmando documentos: " + ++n + " de " + fileArray.length);
                a.info("Firmando documentos: " + n + " de " + fileArray.length);
                a.info("Firmando: " + file.getPath());
                if (this.a.isVisiblePosition() && !bl) {
                    if (this.a.getInvocationMode().equals("Firmador GUI")) {
                        object2 = new aC(null);
                        object5 = new ImageIcon(w.class.getResource("/images/icon.png"));
                        object2.setIconImage(((ImageIcon)object5).getImage());
                        object2.setLocationRelativeTo((Component)this.a);
                        object2.a(this.a.getTheme());
                        ((aC)object2).a = file.getPath();
                        ((aC)object2).b = this.a.a;
                        object2.a(true);
                        ((aC)object2).b = this.a.isOneByOne();
                        ((aC)object2).a = false;
                        ((aC)object2).a = this.a.getStampWordWrap();
                        ((aC)object2).b = this.a.getStampTextSize();
                        ((aC)object2).c = n + " de " + fileArray.length;
                        object2.setAlwaysOnTop(true);
                        object2.setVisible(true);
                        if (((aC)object2).f) {
                            a.warn("Se cancel\u00f3 el proceso de firma digital");
                            throw new Exception("Operaci\u00f3n de firma digital cancelada");
                        }
                        if (!((aC)object2).c) {
                            a.warn("El documento no se puede renderizar");
                            throw new Exception("El documento no se puede renderizar");
                        }
                        this.a.setSignatureReason(((aC)object2).e);
                        this.a.setSignatureStyle(((aC)object2).d);
                        if (((aC)object2).d) {
                            this.a.setImageToStamp(((aC)object2).f);
                            this.a.setStampPage(((aC)object2).c);
                            this.a.setPositionx((int)((aC)object2).a.getX());
                            this.a.setPositiony((int)((aC)object2).a.getY());
                        }
                        bl = ((aC)object2).e;
                    } else {
                        object2 = new aC(null);
                        object5 = new ImageIcon(w.class.getResource("/images/icon.png"));
                        object2.setIconImage(((ImageIcon)object5).getImage());
                        object2.setLocationRelativeTo((Component)this.a);
                        object2.a(this.a.getTheme());
                        ((aC)object2).a = file.getPath();
                        ((aC)object2).b = this.a.a;
                        object2.a(true);
                        ((aC)object2).b = this.a.isOneByOne();
                        ((aC)object2).a = true;
                        ((aC)object2).d = this.a.getImageToStamp();
                        ((aC)object2).a = this.a.getStampWordWrap();
                        ((aC)object2).b = this.a.getStampTextSize();
                        ((aC)object2).c = n + " de " + fileArray.length;
                        object2.a(this.a.getSignatureReason(), this.a.getSignatureStyle(), this.a.getRole());
                        object2.setAlwaysOnTop(true);
                        object2.setVisible(true);
                        if (((aC)object2).f) {
                            a.warn("Se cancel\u00f3 el proceso de firma digital");
                            throw new Exception("Operaci\u00f3n de firma digital cancelada");
                        }
                        if (!((aC)object2).c) {
                            a.warn("El documento no se puede renderizar");
                            throw new Exception("El documento no se puede renderizar");
                        }
                        this.a.setStampPage(((aC)object2).c);
                        this.a.setPositionx((int)((aC)object2).a.getX());
                        this.a.setPositiony((int)((aC)object2).a.getY());
                        bl = ((aC)object2).e;
                    }
                }
                object2 = new Date();
                object5 = this.a.getSignatureReason();
                CertificateToken[] certificateTokenArray = new PAdESSignatureParameters();
                certificateTokenArray.setDigestAlgorithm(DigestAlgorithm.SHA256);
                certificateTokenArray.setSignaturePackaging(g.a(this.a.getSignatureFormat(), this.a.getSignaturePackaging()));
                certificateTokenArray.setReason((String)object5);
                certificateTokenArray.setContactInfo(this.a.getContactInfo());
                certificateTokenArray.setSignerName(g.a(this.a.getCertificate().getCertificate()));
                certificateTokenArray.setLocation(g.a());
                certificateTokenArray.setSigningCertificate(this.a);
                certificateTokenArray.setCertificateChain(this.a);
                if (this.a.isCertificationSignature()) {
                    this.a.v = "S\u00ed";
                    try {
                        object4 = PDDocument.load((File)file);
                        throwable = null;
                        try {
                            if (!object4.getSignatureDictionaries().isEmpty()) {
                                a.warn("No se puede firmar con opci\u00f3n de \u00fanico firmante, el documento a firmar ya contiene por lo menos una firma digital: " + this.a.getDocumentToSign());
                                throw new Exception("No se puede firmar con opci\u00f3n de \u00fanico firmante, el documento a firmar ya contiene por lo menos una firma digital.");
                            }
                            certificateTokenArray.setPermission(CertificationPermission.MINIMAL_CHANGES_PERMITTED);
                            object4.close();
                        }
                        catch (Throwable throwable2) {
                            object3 = throwable2;
                            throwable = throwable2;
                            throw object3;
                        }
                        finally {
                            if (object4 != null) {
                                if (throwable != null) {
                                    try {
                                        object4.close();
                                    }
                                    catch (Throwable throwable3) {
                                        throwable.addSuppressed(throwable3);
                                    }
                                } else {
                                    object4.close();
                                }
                            }
                        }
                    }
                    catch (Exception exception) {
                        throw new Exception(exception.getMessage());
                    }
                }
                if (this.a.getSignatureStyle() > 0) {
                    a.info("Creando representaci\u00f3n gr\u00e1fica de la firma.");
                    object4 = new SignatureImageTextParameters();
                    throwable = new DSSFileFont(this.getClass().getResourceAsStream("/fonts/OpenSansRegular.ttf"));
                    throwable.setSize(this.a.getStampTextSize());
                    object4.setFont((DSSFont)throwable);
                    object4.setBackgroundColor(new Color(255, 255, 255, 0));
                    object4.setTextColor(new Color(0, 0, 0));
                    object3 = "Firmado digitalmente por:\n" + g.a(g.a(this.a.getCertificate().getCertificate(), "CN="), this.a.getStampWordWrap() - 4);
                    object5 = "Motivo: ".concat(String.valueOf(object5));
                    object2 = "Fecha: " + g.a((Date)object2);
                    object = (String)object3 + "\n" + (String)object5 + "\n" + (String)object2;
                    if (this.a.getRole() != null && !this.a.getRole().trim().equals("")) {
                        object = (String)object + "\nCargo: " + this.a.getRole();
                    }
                    object = g.a((String)object, this.a.getStampWordWrap());
                    object4.setText((String)object);
                    throwable = new SignatureFieldParameters();
                    throwable.setOriginX(this.a.getPositionx());
                    throwable.setOriginY(this.a.getPositiony());
                    throwable.setPage(this.a.getStampPage());
                    object4.setPadding(0.0f);
                    object5 = new SignatureImageParameters();
                    object5.setFieldParameters((SignatureFieldParameters)throwable);
                    object5.setBackgroundColor(new Color(255, 255, 255, 0));
                    object5.setZoom(31);
                    object5.setRotation(VisualSignatureRotation.AUTOMATIC);
                    switch (this.a.getSignatureStyle()) {
                        case 1: {
                            object4.setSignerTextPosition(SignerTextPosition.RIGHT);
                            object5.setTextParameters((SignatureImageTextParameters)object4);
                            object5.setImage((DSSDocument)new FileDocument(this.a.getImageToStamp()));
                            break;
                        }
                        case 2: {
                            object4.setSignerTextPosition(SignerTextPosition.BOTTOM);
                            object4.setSignerTextHorizontalAlignment(SignerTextHorizontalAlignment.LEFT);
                            object5.setTextParameters((SignatureImageTextParameters)object4);
                            object5.setImage((DSSDocument)new FileDocument(this.a.getImageToStamp()));
                            break;
                        }
                        case 3: {
                            object5.setImage((DSSDocument)new FileDocument(this.a.getImageToStamp()));
                            object4.setText(" ");
                            object4.setSignerTextPosition(SignerTextPosition.LEFT);
                            object5.setTextParameters((SignatureImageTextParameters)object4);
                            break;
                        }
                        case 4: {
                            object5.setTextParameters((SignatureImageTextParameters)object4);
                            break;
                        }
                        default: {
                            object4.setSignerTextPosition(SignerTextPosition.RIGHT);
                            object5.setTextParameters((SignatureImageTextParameters)object4);
                            object5.setImage((DSSDocument)new FileDocument(this.a.getImageToStamp()));
                        }
                    }
                    certificateTokenArray.setImageParameters((SignatureImageParameters)object5);
                }
                switch (this.a.getSignatureLevel()) {
                    case "B": {
                        certificateTokenArray.setSignatureLevel(SignatureLevel.PAdES_BASELINE_B);
                        a.info("Formato y nivel de firma: PAdES_BASELINE_B");
                        break;
                    }
                    case "T": {
                        certificateTokenArray.setSignatureLevel(SignatureLevel.PAdES_BASELINE_T);
                        a.info("Formato y nivel de firma: PAdES_BASELINE_T");
                        break;
                    }
                    case "LTA": {
                        certificateTokenArray.setSignatureLevel(SignatureLevel.PAdES_BASELINE_LTA);
                        a.info("Formato y nivel de firma: PAdES_BASELINE_LTA");
                        break;
                    }
                    default: {
                        certificateTokenArray.setSignatureLevel(SignatureLevel.PAdES_BASELINE_B);
                        a.info("Formato y nivel de firma: PAdES_BASELINE_B");
                    }
                }
                this.a.j = this.a.getSignatureLevel();
                this.a.l = certificateTokenArray.getSignaturePackaging().equals((Object)SignaturePackaging.ENVELOPED) || certificateTokenArray.getSignaturePackaging().equals((Object)SignaturePackaging.ENVELOPING) ? "S\u00ed" : "No";
                object4 = new PAdESService((CertificateVerifier)this.a);
                if (certificateTokenArray.getSignatureLevel() != SignatureLevel.PAdES_BASELINE_B) {
                    a.info("La firma se generar\u00e1 usando TSA: " + this.a.getWebTsa());
                    PAdESTimestampParameters pAdESTimestampParameters = new PAdESTimestampParameters();
                    pAdESTimestampParameters.setDigestAlgorithm(DigestAlgorithm.SHA256);
                    certificateTokenArray.setArchiveTimestampParameters((CAdESTimestampParameters)pAdESTimestampParameters);
                    certificateTokenArray.setContentTimestampParameters((CAdESTimestampParameters)pAdESTimestampParameters);
                    certificateTokenArray.setSignatureTimestampParameters((CAdESTimestampParameters)pAdESTimestampParameters);
                    object3 = new OnlineTSPSource(this.a.getWebTsa());
                    object3.setNonceSource((NonceSource)new SecureRandomNonceSource());
                    object5 = new TimestampDataLoader();
                    if (!this.a.getUserTsa().equals("") && !this.a.getPasswordTsa().equals("")) {
                        object2 = new HttpHost(this.a.getWebTsa());
                        object = new HostConnection();
                        object.setHost(object2.getHostName());
                        pAdESTimestampParameters = new UserCredentials();
                        pAdESTimestampParameters.setUsername(this.a.getUserTsa());
                        pAdESTimestampParameters.setPassword(this.a.getPasswordTsa());
                        object5.addAuthentication((HostConnection)object, (UserCredentials)pAdESTimestampParameters);
                    }
                    object3.setDataLoader((DataLoader)object5);
                    object4.setTspSource((TSPSource)object3);
                }
                throwable = g.a(file, this.a.getGd());
                try {
                    a.info("Generando la informaci\u00f3n para firmar.");
                    object3 = object4.getDataToSign((DSSDocument)throwable, (PAdESSignatureParameters)certificateTokenArray);
                }
                catch (DSSException dSSException) {
                    throw new Exception(dSSException.getMessage());
                }
                try {
                    a.info("Se est\u00e1 enviando la informaci\u00f3n para firmar al m\u00f3dulo criptogr\u00e1fico.");
                    this.a.setAlwaysOnTop(false);
                    object5 = this.a.sign((ToBeSigned)object3, certificateTokenArray.getDigestAlgorithm(), this.a);
                    this.a.setAlwaysOnTop(true);
                    a.info("Se recibi\u00f3 la informaci\u00f3n firmada del m\u00f3dulo criptogr\u00e1fico.");
                }
                catch (DSSException dSSException) {
                    this.a.setAlwaysOnTop(true);
                    a.error(dSSException.getMessage());
                    throw new Exception("Operaci\u00f3n de firma digital cancelada.");
                }
                try {
                    a.info("Insertando la firma en el documento.");
                    try {
                        object2 = object4.signDocument((DSSDocument)throwable, (PAdESSignatureParameters)certificateTokenArray, (SignatureValue)object5);
                    }
                    catch (Exception exception) {
                        object = exception;
                        if (exception instanceof AlertException) {
                            g.a();
                            object2 = object4.signDocument((DSSDocument)throwable, (PAdESSignatureParameters)certificateTokenArray, (SignatureValue)object5);
                        }
                        if (!((Throwable)object).getMessage().contains("not enough space")) {
                            throw new Exception(((Throwable)object).getMessage());
                        }
                        certificateTokenArray.setContentSize(18944);
                        object2 = object4.signDocument((DSSDocument)throwable, (PAdESSignatureParameters)certificateTokenArray, (SignatureValue)object5);
                    }
                    if (certificateTokenArray.getSignatureLevel() != SignatureLevel.PAdES_BASELINE_B) {
                        if (n == 1) {
                            object = new PDFDocumentValidator((DSSDocument)object2);
                            object.setCertificateVerifier((CertificateVerifier)this.a);
                            List list = object.getSignatures();
                            List list2 = ((AdvancedSignature)list.get(list.size() - 1)).getSignatureTimestamps();
                            object5 = (TimestampToken)list2.get(list2.size() - 1);
                            certificateTokenArray = this.a(((CertificateToken)object5.getCertificates().get(object5.getCertificates().size() - 1)).getCertificate());
                            a.warn("\u00daltima firma de sello de tiempo: " + g.a(object5.getGenerationTime()));
                            if (certificateTokenArray.length == 1) {
                                this.a.u = g.b(certificateTokenArray[0].getCertificate(), "CN=");
                                this.a.t = "Sin especificar";
                                break block63;
                            } else {
                                this.a.u = g.b(certificateTokenArray[0].getCertificate(), "CN=");
                                this.a.t = g.a(certificateTokenArray[certificateTokenArray.length - 1].getCertificate(), "CN=");
                            }
                        }
                        break block63;
                    }
                    this.a.u = "Sin especificar";
                    this.a.t = "Sin especificar";
                }
                catch (DSSException dSSException) {
                    a.warn("Error al generar el documento con la informaci\u00f3n firmada.");
                    throw new Exception(dSSException.getMessage());
                }
            }
            object = g.a(this.a.getSignatureFormat(), this.a.getSignaturePackaging(), this.a.getOutputDirectory(), file.getName());
            object2.save((String)object);
            a.info("EL documento fue firmado satisfactoriamente.");
            this.a.m = g.b(file.getName());
            l.a((X)this.a);
            ++n3;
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
