module unit_541dfb (
    input clk,
    input rst_n,
    input x,
    output reg hit
);
  reg [4:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd5) && ({h, x} == 6'b100000);
  always @(posedge clk) begin
    if (!rst_n) begin h <= 5'd0; cnt <= 3'd0; hit <= 1'b0; end
    else begin
      hit <= m;
      if (m) begin h <= 5'd0; cnt <= 3'd0; end
      else begin
        h <= {h[3:0], x};
        if (cnt != 3'd5) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
