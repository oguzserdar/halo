module stage_66e0ae_tbl (
    input clk,
    input rst_n,
    input x,
    output [1:0] y
);
  reg [3:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 4'd0;
    else
      case (st)
        4'd0: case (x) 1'd0: st <= 4'd1; 1'd1: st <= 4'd1; endcase
        4'd1: case (x) 1'd0: st <= 4'd2; 1'd1: st <= 4'd2; endcase
        4'd2: case (x) 1'd0: st <= 4'd3; 1'd1: st <= 4'd3; endcase
        4'd3: case (x) 1'd0: st <= 4'd4; 1'd1: st <= 4'd4; endcase
        4'd4: case (x) 1'd0: st <= 4'd5; 1'd1: st <= 4'd5; endcase
        4'd5: case (x) 1'd0: st <= 4'd6; 1'd1: st <= 4'd6; endcase
        4'd6: case (x) 1'd0: st <= 4'd7; 1'd1: st <= 4'd7; endcase
        4'd7: case (x) 1'd0: st <= 4'd8; 1'd1: st <= 4'd8; endcase
        4'd8: case (x) 1'd0: st <= 4'd9; 1'd1: st <= 4'd8; endcase
        4'd9: case (x) 1'd0: st <= 4'd10; 1'd1: st <= 4'd10; endcase
        4'd10: case (x) 1'd0: st <= 4'd11; 1'd1: st <= 4'd11; endcase
        4'd11: case (x) 1'd0: st <= 4'd0; 1'd1: st <= 4'd0; endcase
        default: st <= 4'd0;
      endcase
  end
  always @* begin
    case (st)
      4'd0: o = 2'd0;
      4'd1: o = 2'd0;
      4'd2: o = 2'd0;
      4'd3: o = 2'd0;
      4'd4: o = 2'd1;
      4'd5: o = 2'd1;
      4'd6: o = 2'd1;
      4'd7: o = 2'd1;
      4'd8: o = 2'd1;
      4'd9: o = 2'd2;
      4'd10: o = 2'd2;
      4'd11: o = 2'd2;
      default: o = 2'd0;
    endcase
  end
  assign y = o;
endmodule

module stage_66e0ae (
    input clk,
    input rst_n,
    input req,
    output [1:0] light
);
  wire [0:0] x_w = {req};
  wire [1:0] y_w;
  stage_66e0ae_tbl u_tbl (.clk(clk), .rst_n(rst_n), .x(x_w), .y(y_w));
  assign {light} = y_w;
endmodule
