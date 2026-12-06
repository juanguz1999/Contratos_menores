/*
 * Decompiled with CFR 0.152.
 * 
 * Could not load the following classes:
 *  X
 *  aC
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
 *  eu.europa.esig.dss.validation.CertificateVerifier
 *  eu.europa.esig.dss.validation.CommonCertificateVerifier
 *  org.apache.hc.core5.http.HttpHost
 *  org.apache.pdfbox.pdmodel.PDDocument
 *  org.slf4j.Logger
 *  org.slf4j.LoggerFactory
 */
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
import eu.europa.esig.dss.validation.CertificateVerifier;
import eu.europa.esig.dss.validation.CommonCertificateVerifier;
import java.awt.Color;
import java.io.ByteArrayInputStream;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.Base64;
import java.util.Date;
import javax.swing.ImageIcon;
import org.apache.hc.core5.http.HttpHost;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import pe.gob.pcm.sgtd.firmaperu.lib.dto.SignatureParameters;

/*
 * Duplicate member names - consider using --renamedupmembers true
 */
public class u {
    public static final Logger a = LoggerFactory.getLogger(u.class);
    public final SignatureParameters a;
    private CertificateToken a;
    private CertificateToken[] a;
    public TrustedListsCertificateSource a;
    public CommonCertificateVerifier a;
    public PAdESSignatureParameters a;
    public PAdESService a;
    public final X a;
    public boolean a;
    public String a;
    public String b;
    public String c;
    public String d;
    public String e;

    public u(SignatureParameters signatureParameters, X x) {
        this.a = signatureParameters;
        this.a = x;
    }

    /*
     * Enabled aggressive block sorting
     * Enabled unnecessary exception pruning
     * Enabled aggressive exception aggregation
     */
    public final void a() {
        try {
            u u2 = this;
            Object object = (X509Certificate)CertificateFactory.getInstance("X.509").generateCertificate(new ByteArrayInputStream(u2.d.getBytes(StandardCharsets.UTF_8.name())));
            File file = g.a();
            a.info("Ruta de archivos temporales: " + file.getPath());
            a.info("Obteniendo el certificado de firma.");
            u2.a = new CertificateToken((X509Certificate)object);
            a.info("Certificado de firma con CN: " + g.a(u2.a.getCertificate(), "CN="));
            a.info("Cargando ruta de certificaci\u00f3n.");
            u2.a = g.a(null, u2.a.getCertificate());
            Object object2 = new CommonCertificateSource();
            Object object3 = u2.a;
            int n = u2.a.length;
            for (int i = 0; i < n; ++i) {
                object = object3[i];
                object2.addCertificate((CertificateToken)object);
            }
            u2.a = g.a(u2.a.getWebTsl(), u2.a.isVerifyTsl());
            a.info("Validando certificados de la ruta de certificaci\u00f3n.");
            object3 = g.a(u2.a, (CommonCertificateSource)object2, u2.a);
            if (!((String)object3).equals("")) {
                a.warn("Ruta de certificaci\u00f3n no correcta.");
                throw new Exception(((String)object3).replace(", ", "\n"));
            }
            a.info("Certificados v\u00e1lidos.");
            u2.a = g.a(u2.a);
            u2.a.i = "PAdES";
            if (u2.a.length == 1) {
                u2.a.s = g.b(u2.a[0].getCertificate(), "CN=");
                u2.a.r = "Sin especificar";
            } else {
                u2.a.s = g.b(u2.a[0].getCertificate(), "CN=");
                u2.a.r = g.a(u2.a[u2.a.length - 1].getCertificate(), "CN=");
            }
            u2 = this;
            object = g.a(new File(u2.a.getDocumentToSign()));
            if (object != null) {
                throw new Exception((String)object);
            }
            if (u2.a.isVisiblePosition()) {
                if (u2.a.getInvocationMode().equals("Firmador GUI")) {
                    object = new aC(null);
                    ImageIcon imageIcon = new ImageIcon(w.class.getResource("/images/icon.png"));
                    object.setIconImage(imageIcon.getImage());
                    object.setLocationRelativeTo(null);
                    object.a(u2.a.getTheme());
                    ((aC)object).a = u2.a.getDocumentToSign();
                    ((aC)object).b = g.a(u2.a.getCertificate(), "CN=");
                    object.a(false);
                    ((aC)object).a = false;
                    ((aC)object).a = u2.a.getStampWordWrap();
                    ((aC)object).b = u2.a.getStampTextSize();
                    object.setAlwaysOnTop(true);
                    object.setVisible(true);
                    if (((aC)object).f) {
                        a.warn("Se cancel\u00f3 el proceso de firma digital");
                        throw new Exception("Operaci\u00f3n de firma digital cancelada");
                    }
                    if (!((aC)object).c) {
                        a.warn("El documento no se puede renderizar");
                        throw new Exception("El documento no se puede renderizar");
                    }
                    u2.a.setSignatureReason(((aC)object).e);
                    u2.a.setSignatureStyle(((aC)object).d);
                    if (((aC)object).d) {
                        u2.a.setImageToStamp(((aC)object).f);
                        u2.a.setStampPage(((aC)object).c);
                        u2.a.setPositionx((int)((aC)object).a.getX());
                        u2.a.setPositiony((int)((aC)object).a.getY());
                    }
                } else {
                    object = new aC(null);
                    ImageIcon imageIcon = new ImageIcon(w.class.getResource("/images/icon.png"));
                    object.setIconImage(imageIcon.getImage());
                    object.setLocationRelativeTo(null);
                    object.a(u2.a.getTheme());
                    ((aC)object).a = u2.a.getDocumentToSign();
                    ((aC)object).b = g.a(u2.a.getCertificate(), "CN=");
                    object.a(false);
                    ((aC)object).a = true;
                    ((aC)object).d = u2.a.getImageToStamp();
                    ((aC)object).a = u2.a.getStampWordWrap();
                    ((aC)object).b = u2.a.getStampTextSize();
                    object.a(u2.a.getSignatureReason(), u2.a.getSignatureStyle(), u2.a.getRole());
                    object.setAlwaysOnTop(true);
                    object.setVisible(true);
                    if (((aC)object).f) {
                        a.warn("Se cancel\u00f3 el proceso de firma digital");
                        throw new Exception("Operaci\u00f3n de firma digital cancelada");
                    }
                    if (!((aC)object).c) {
                        a.warn("El documento no se puede renderizar");
                        throw new Exception("El documento no se puede renderizar");
                    }
                    if (((aC)object).d) {
                        u2.a.setStampPage(((aC)object).c);
                        u2.a.setPositionx((int)((aC)object).a.getX());
                        u2.a.setPositiony((int)((aC)object).a.getY());
                    }
                }
            }
            object = new Date();
            Object object4 = u2.a.getSignatureReason();
            u2.a = new PAdESSignatureParameters();
            u2.a.setDigestAlgorithm(DigestAlgorithm.SHA256);
            u2.a.setSignaturePackaging(g.a(u2.a.getSignatureFormat(), u2.a.getSignaturePackaging()));
            u2.a.setReason((String)object4);
            u2.a.setContactInfo(u2.a.getContactInfo());
            u2.a.setSignerName(g.a(u2.a.getCertificate()));
            u2.a.setLocation(g.a());
            u2.a.setSigningCertificate(u2.a);
            u2.a.setCertificateChain(u2.a);
            if (u2.a.isCertificationSignature()) {
                u2.a.v = "S\u00ed";
                try {
                    object2 = PDDocument.load((File)new File(u2.a.getDocumentToSign()));
                    object3 = null;
                    try {
                        if (!object2.getSignatureDictionaries().isEmpty()) {
                            a.warn("No se puede firmar con opci\u00f3n de \u00fanico firmante, el documento a firmar ya contiene por lo menos una firma digital: " + u2.a.getDocumentToSign());
                            throw new Exception("No se puede firmar con opci\u00f3n de \u00fanico firmante, el documento a firmar ya contiene por lo menos una firma digital.");
                        }
                        u2.a.setPermission(CertificationPermission.MINIMAL_CHANGES_PERMITTED);
                        object2.close();
                    }
                    catch (Throwable throwable) {
                        Throwable throwable2 = throwable;
                        object3 = throwable;
                        throw throwable2;
                    }
                    finally {
                        if (object2 != null) {
                            if (object3 != null) {
                                try {
                                    object2.close();
                                }
                                catch (Throwable throwable) {
                                    ((Throwable)object3).addSuppressed(throwable);
                                }
                            } else {
                                object2.close();
                            }
                        }
                    }
                }
                catch (Exception exception) {
                    throw new Exception(exception.getMessage());
                }
            }
            if (u2.a.getSignatureStyle() > 0) {
                a.info("Creando representaci\u00f3n gr\u00e1fica de la firma.");
                object2 = new SignatureImageTextParameters();
                object3 = new DSSFileFont(u2.getClass().getResourceAsStream("/fonts/OpenSansRegular.ttf"));
                object3.setSize((float)u2.a.getStampTextSize());
                object2.setFont((DSSFont)object3);
                object2.setBackgroundColor(new Color(255, 255, 255, 0));
                object2.setTextColor(new Color(0, 0, 0));
                String string = "Firmado digitalmente por:\n" + g.a(g.a(u2.a.getCertificate(), "CN="), u2.a.getStampWordWrap() - 4);
                object4 = "Motivo: ".concat(String.valueOf(object4));
                object = "Fecha: " + g.a((Date)object);
                object4 = string + "\n" + (String)object4 + "\n" + (String)object;
                if (u2.a.getRole() != null && !u2.a.getRole().trim().equals("")) {
                    object4 = (String)object4 + "\nCargo: " + u2.a.getRole();
                }
                object4 = g.a((String)object4, u2.a.getStampWordWrap());
                object2.setText((String)object4);
                object = new SignatureFieldParameters();
                object.setOriginX((float)u2.a.getPositionx());
                object.setOriginY((float)u2.a.getPositiony());
                object.setPage(u2.a.getStampPage());
                object2.setPadding(0.0f);
                object4 = new SignatureImageParameters();
                object4.setFieldParameters((SignatureFieldParameters)object);
                object4.setBackgroundColor(new Color(255, 255, 255, 0));
                object4.setZoom(31);
                object4.setRotation(VisualSignatureRotation.AUTOMATIC);
                switch (u2.a.getSignatureStyle()) {
                    case 1: {
                        object2.setSignerTextPosition(SignerTextPosition.RIGHT);
                        object4.setTextParameters((SignatureImageTextParameters)object2);
                        object4.setImage((DSSDocument)new FileDocument(u2.a.getImageToStamp()));
                        break;
                    }
                    case 2: {
                        object2.setSignerTextPosition(SignerTextPosition.BOTTOM);
                        object2.setSignerTextHorizontalAlignment(SignerTextHorizontalAlignment.LEFT);
                        object4.setTextParameters((SignatureImageTextParameters)object2);
                        object4.setImage((DSSDocument)new FileDocument(u2.a.getImageToStamp()));
                        break;
                    }
                    case 3: {
                        object4.setImage((DSSDocument)new FileDocument(u2.a.getImageToStamp()));
                        object2.setText(" ");
                        object2.setSignerTextPosition(SignerTextPosition.LEFT);
                        object4.setTextParameters((SignatureImageTextParameters)object2);
                        break;
                    }
                    case 4: {
                        object4.setTextParameters((SignatureImageTextParameters)object2);
                        break;
                    }
                    default: {
                        object2.setSignerTextPosition(SignerTextPosition.RIGHT);
                        object4.setTextParameters((SignatureImageTextParameters)object2);
                        object4.setImage((DSSDocument)new FileDocument(u2.a.getImageToStamp()));
                    }
                }
                u2.a.setImageParameters((SignatureImageParameters)object4);
            }
            switch (u2.a.getSignatureLevel()) {
                case "B": {
                    u2.a.setSignatureLevel(SignatureLevel.PAdES_BASELINE_B);
                    a.info("Formato y nivel de firma: PAdES_BASELINE_B");
                    break;
                }
                case "T": {
                    u2.a.setSignatureLevel(SignatureLevel.PAdES_BASELINE_T);
                    a.info("Formato y nivel de firma: PAdES_BASELINE_T");
                    break;
                }
                case "LTA": {
                    u2.a.setSignatureLevel(SignatureLevel.PAdES_BASELINE_LTA);
                    a.info("Formato y nivel de firma: PAdES_BASELINE_LTA");
                    break;
                }
                default: {
                    u2.a.setSignatureLevel(SignatureLevel.PAdES_BASELINE_B);
                    a.info("Formato y nivel de firma: PAdES_BASELINE_B");
                }
            }
            u2.a.j = u2.a.getSignatureLevel();
            u2.a.l = u2.a.getSignaturePackaging().equals((Object)SignaturePackaging.ENVELOPED) || u2.a.getSignaturePackaging().equals((Object)SignaturePackaging.ENVELOPING) ? "S\u00ed" : "No";
            u2.a = new PAdESService((CertificateVerifier)u2.a);
            if (u2.a.getSignatureLevel() != SignatureLevel.PAdES_BASELINE_B) {
                a.info("La firma se generar\u00e1 usando TSA: " + u2.a.getWebTsa());
                object2 = new PAdESTimestampParameters();
                object2.setDigestAlgorithm(DigestAlgorithm.SHA256);
                u2.a.setArchiveTimestampParameters((CAdESTimestampParameters)object2);
                u2.a.setContentTimestampParameters((CAdESTimestampParameters)object2);
                u2.a.setSignatureTimestampParameters((CAdESTimestampParameters)object2);
                OnlineTSPSource onlineTSPSource = new OnlineTSPSource(u2.a.getWebTsa());
                onlineTSPSource.setNonceSource((NonceSource)new SecureRandomNonceSource());
                TimestampDataLoader timestampDataLoader = new TimestampDataLoader();
                if (!u2.a.getUserTsa().equals("") && !u2.a.getPasswordTsa().equals("")) {
                    object4 = new HttpHost(u2.a.getWebTsa());
                    object = new HostConnection();
                    object.setHost(object4.getHostName());
                    object4 = new UserCredentials();
                    object4.setUsername(u2.a.getUserTsa());
                    object4.setPassword(u2.a.getPasswordTsa());
                    timestampDataLoader.addAuthentication((HostConnection)object, (UserCredentials)object4);
                }
                onlineTSPSource.setDataLoader((DataLoader)timestampDataLoader);
                u2.a.setTspSource((TSPSource)onlineTSPSource);
            }
            object2 = new File(u2.a.getDocumentToSign());
            FileDocument fileDocument = new FileDocument((File)object2);
            try {
                a.info("Generando la informaci\u00f3n para firmar.");
                ToBeSigned toBeSigned = u2.a.getDataToSign((DSSDocument)fileDocument, u2.a);
                object = DigestAlgorithm.SHA256.getName();
                try {
                    object4 = MessageDigest.getInstance((String)object);
                }
                catch (NoSuchAlgorithmException noSuchAlgorithmException) {
                    a.warn(noSuchAlgorithmException.getMessage());
                    throw new DSSException((Throwable)noSuchAlgorithmException);
                }
                object = g.a(((MessageDigest)object4).digest(toBeSigned.getBytes()), (String)object);
                u2.c = Base64.getEncoder().encodeToString((byte[])object);
                a.info("Se est\u00e1 enviando la informaci\u00f3n para firmar al m\u00f3dulo criptogr\u00e1fico.");
            }
            catch (DSSException dSSException) {
                throw new Exception(dSSException.getMessage());
            }
            this.a = true;
            return;
        }
        catch (Exception exception) {
            this.a = false;
            this.b = exception.getMessage();
            return;
        }
    }

    public final CertificateToken[] a(X509Certificate x509Certificate) {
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
}
