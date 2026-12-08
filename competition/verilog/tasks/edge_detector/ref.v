module edge_detector (
  input clk,
  input rst,
  input d,
  output reg rise,
  output reg fall
);
  reg prev;
  always @(posedge clk) begin
    if (rst) begin
      prev <= 1'b0;
      rise <= 1'b0;
      fall <= 1'b0;
    end else begin
      rise <= d & ~prev;
      fall <= ~d & prev;
      prev <= d;
    end
  end
endmodule
