module engine_65eb58 (
    input clk,
    input rst_n,
    input x,
    output reg hit
);
  reg [5:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd6) && ({h, x} == 7'b0100001);
  always @(posedge clk) begin
    if (!rst_n) begin h <= 6'd0; cnt <= 3'd0; hit <= 1'b0; end
    else begin
      hit <= m;
      if (m) begin h <= 6'd0; cnt <= 3'd0; end
      else begin
        h <= {h[4:0], x};
        if (cnt != 3'd6) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
